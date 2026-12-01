#!/usr/bin/env python3
"""Build the release artifacts for the Rust verifier.

Two things ship: a `ovo-verify` binary per platform, and a zip holding the
browser page with the WebAssembly module it loads. Both are built here and
nowhere else — CI runs this script, so the bytes a user downloads are the bytes
this script produces.

    python3 scripts/package_verifier.py cli                    # host target
    python3 scripts/package_verifier.py cli --target X         # cross build
    python3 scripts/package_verifier.py wasm
    python3 scripts/package_verifier.py all --target X

Each artifact gets a `.sha256` sidecar next to it, so the release job can merge
them into one `SHA256SUMS` without two jobs writing the same file.

Archives are reproducible: entries are sorted, timestamps are pinned and
ownership is zeroed. Rebuilding from the same commit therefore produces the
same digest, which is the only way a published checksum means anything.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VERIFIER = REPO / "verifier-rs"
DIST = VERIFIER / "dist"

# Pinned so the archives do not depend on who unpacked them where.
FIXED_TIME = 0
ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def run(argv: list[str], cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(
            argv, cwd=cwd, check=True, capture_output=True, text=True
        )
    except FileNotFoundError:
        raise SystemExit(f"missing command: {argv[0]}")
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout or "")
        sys.stderr.write(error.stderr or "")
        raise SystemExit(f"command failed: {' '.join(argv)}")
    return completed.stdout


def package_version() -> str:
    """The Python package version, which the Cargo version must equal.

    Read the literal instead of executing ``setup.py``: the Windows runner's
    Python has no setuptools, and importing it only to print a version string
    is a needless environment dependency.
    """
    import re

    text = (REPO / "setup.py").read_text(encoding="utf-8")
    match = re.search(r'version\s*=\s*"([^"]+)"', text)
    if not match:
        raise SystemExit("setup.py has no version literal")
    return match.group(1)


def host_target() -> str:
    for line in run(["rustc", "-vV"]).splitlines():
        if line.startswith("host: "):
            return line[len("host: "):].strip()
    raise SystemExit("could not read the host target from `rustc -vV`")


def commit() -> str:
    return run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO).strip()


def wasm_bindgen_version(path: str) -> str:
    return run([path, "--version"]).strip().rsplit(" ", 1)[-1]


def locked_wasm_bindgen() -> str:
    """The wasm-bindgen version Cargo.lock resolved, which the CLI must match."""
    lock = (VERIFIER / "Cargo.lock").read_text(encoding="utf-8")
    for block in lock.split("[[package]]"):
        if 'name = "wasm-bindgen"' in block:
            for line in block.splitlines():
                if line.startswith("version = "):
                    return line.split('"')[1]
    raise SystemExit("Cargo.lock has no wasm-bindgen entry; build once first")


def write_sidecar(artifact: Path) -> Path:
    """A `.sha256` file in `sha256sum -c` format."""
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    sidecar = artifact.with_name(artifact.name + ".sha256")
    sidecar.write_text(f"{digest}  {artifact.name}\n", encoding="utf-8")
    return sidecar


def manifest(version: str, target: str, what: str) -> str:
    return (
        f"{what} {version}\n"
        f"target: {target}\n"
        f"commit: {commit()}\n"
        f"\n"
        f"Answers exactly what ovo-lab {version} answers: the conformance corpus\n"
        f"in verifier-rs/conformance/ records Python's answer for every input and\n"
        f"this build replays all of them. Known differences are listed in\n"
        f"verifier-rs/conformance/DIVERGENCES.md.\n"
    )


def package_cli(target: str, version: str, out: Path) -> Path:
    run(
        ["cargo", "build", "--release", "-p", "ovo-verify-cli", "--target", target],
        cwd=VERIFIER,
    )
    profile = VERIFIER / "target" / target / "release"
    name = "ovo-verify.exe" if target.endswith("windows-msvc") else "ovo-verify"
    binary = profile / name
    if not binary.is_file():
        raise SystemExit(f"cargo built nothing at {binary}")

    stem = f"ovo-verify-{version}-{target}"
    stage = Path(tempfile.mkdtemp()) / stem
    stage.mkdir()
    shutil.copy2(binary, stage / name)
    shutil.copy2(VERIFIER / "README.md", stage / "README.md")
    shutil.copy2(REPO / "LICENSE", stage / "LICENSE")
    (stage / "MANIFEST.txt").write_text(
        manifest(version, target, "ovo-verify"), encoding="utf-8"
    )

    out.mkdir(parents=True, exist_ok=True)
    if target.endswith("windows-msvc"):
        artifact = out / f"{stem}.zip"
        with zipfile.ZipFile(artifact, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(stage.rglob("*")):
                if not path.is_file():
                    continue
                info = zipfile.ZipInfo(path.relative_to(stage.parent).as_posix(), ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, path.read_bytes())
    else:
        artifact = out / f"{stem}.tar.gz"
        archive_bytes = io.BytesIO()
        with gzip.GzipFile(fileobj=archive_bytes, mode="wb", mtime=FIXED_TIME) as packed:
            with tarfile.open(fileobj=packed, mode="w") as archive:
                for path in sorted(stage.rglob("*")):
                    if not path.is_file():
                        continue
                    relative = path.relative_to(stage)
                    info = tarfile.TarInfo(f"{stem}/{relative.as_posix()}")
                    info.size = path.stat().st_size
                    info.mtime = FIXED_TIME
                    info.mode = 0o755 if relative.name == name else 0o644
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    archive.addfile(info, io.BytesIO(path.read_bytes()))
        artifact.write_bytes(archive_bytes.getvalue())
    shutil.rmtree(stage.parent, ignore_errors=True)
    write_sidecar(artifact)
    return artifact


def package_wasm(version: str, out: Path, bindgen: str) -> Path:
    wanted = locked_wasm_bindgen()
    found = wasm_bindgen_version(bindgen)
    if found != wanted:
        raise SystemExit(
            f"wasm-bindgen {found} cannot process a module built by wasm-bindgen "
            f"{wanted}; install the matching CLI:\n"
            f"  cargo install wasm-bindgen-cli --version {wanted}"
        )
    target = "wasm32-unknown-unknown"
    run(
        ["cargo", "build", "--release", "-p", "ovo-verify-wasm", "--target", target],
        cwd=VERIFIER,
    )
    module = VERIFIER / "target" / target / "release" / "ovo_verify_wasm.wasm"
    stem = f"ovo-verify-web-{version}"
    stage = Path(tempfile.mkdtemp()) / stem
    stage.mkdir()
    run([bindgen, "--target", "web", "--out-dir", str(stage / "pkg"), str(module)])
    shutil.copy2(VERIFIER / "web" / "verify.html", stage / "verify.html")
    shutil.copy2(VERIFIER / "README.md", stage / "README.md")
    (stage / "MANIFEST.txt").write_text(
        manifest(version, "wasm32-unknown-unknown", "ovo-verify-web"), encoding="utf-8"
    )

    out.mkdir(parents=True, exist_ok=True)
    artifact = out / f"{stem}.zip"
    with zipfile.ZipFile(artifact, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(stage.rglob("*")):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(path.relative_to(stage.parent).as_posix(), ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    shutil.rmtree(stage.parent, ignore_errors=True)
    write_sidecar(artifact)
    return artifact


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=["cli", "wasm", "all"])
    parser.add_argument("--target", default=None, help="cargo target triple; defaults to the host")
    parser.add_argument("--out", default=str(DIST), help="output directory")
    parser.add_argument("--wasm-bindgen", default="wasm-bindgen", help="path to the wasm-bindgen CLI")
    arguments = parser.parse_args(argv)

    version = package_version()
    out = Path(arguments.out).resolve()
    target = arguments.target or host_target()
    print(f"ovo-verify {version} -> {target}")

    produced = []
    if arguments.what in ("cli", "all"):
        produced.append(package_cli(target, version, out))
    if arguments.what in ("wasm", "all"):
        produced.append(package_wasm(version, out, arguments.wasm_bindgen))
    for artifact in produced:
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        print(f"  {artifact.name}  {artifact.stat().st_size:>9,} bytes  {digest[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
