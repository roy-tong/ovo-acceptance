#!/usr/bin/env python3
"""Build wheels and verify a clean install for every product.

This is the E-03 check: development-tree imports are not evidence that an
external user gets the same capability. Each product is built into a temp
wheelhouse, installed into an isolated venv with no index access, and asked
for its version through the declared console script.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent
PRODUCTS = (
    ("askovo", Path(os.environ.get("ASKKOVO_HOME") or (FAMILY / "Askovo")),
     "askovo", ["askovo", "--version"]),
    ("folovo", Path(os.environ.get("FOLOVO_HOME") or (FAMILY / "Folovo")),
     "folovo", ["folovo", "--version"]),
    ("verovo", Path(os.environ.get("VEROVO_HOME")
                    or (FAMILY / "Verovo/代码仓库/healthcheck")),
     "verovo", ["verovo", "--version"]),
    ("growovo", Path(os.environ.get("GROWOVO_HOME")
                     or (FAMILY / "Growovo/代码仓库/Growovo")),
     "growovo", ["mkt", "--help"]),
)


def run(argv, cwd=None, timeout=180):
    return subprocess.run(argv, cwd=str(cwd) if cwd else None, text=True,
                          capture_output=True, timeout=timeout)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", default="")
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    work = Path(args.work_dir).expanduser() if args.work_dir else Path(
        tempfile.mkdtemp(prefix="ovo-install-check-"))
    work.mkdir(parents=True, exist_ok=True)
    wheelhouse = work / "wheels"
    wheelhouse.mkdir(exist_ok=True)
    venv = work / "venv"
    results = []
    try:
        built = {}
        for name, repo, package, command in PRODUCTS:
            if not repo.is_dir():
                results.append({"product": name, "status": "missing_repo", "repo": str(repo)})
                continue
            done = run([sys.executable, "-m", "build", "--wheel",
                        "--outdir", str(wheelhouse), str(repo)], timeout=600)
            wheels = sorted(wheelhouse.glob(package.replace("-", "_") + "-*.whl"))
            if done.returncode != 0 or not wheels:
                results.append({
                    "product": name,
                    "status": "build_tooling_unavailable" if "No module named build" in (done.stderr or "")
                    else "build_failed",
                    "returncode": done.returncode,
                    "stderr": (done.stderr or done.stdout)[-1200:],
                })
                continue
            built[name] = wheels[-1]
        if built:
            created = run([sys.executable, "-m", "venv", str(venv)], timeout=180)
            if created.returncode != 0:
                results.append({"product": "*", "status": "venv_failed",
                                "stderr": (created.stderr or created.stdout)[-1200:]})
            else:
                pip = venv / "bin" / "pip"
                install = run([str(pip), "install", "--no-index", "--no-deps",
                               "--find-links", str(wheelhouse)]
                              + [str(path) for path in built.values()], timeout=300)
                for name, repo, package, command in PRODUCTS:
                    if name not in built:
                        continue
                    exe = venv / "bin" / command[0]
                    if not exe.is_file():
                        results.append({"product": name, "status": "script_missing",
                                        "wheel": built[name].name,
                                        "install_returncode": install.returncode,
                                        "stderr": (install.stderr or install.stdout)[-800:]})
                        continue
                    done = run([str(exe)] + command[1:], cwd=work, timeout=120)
                    meta = run([str(venv / "bin" / "python"), "-c",
                                "import importlib.metadata as m; print(m.version(%r))" % package],
                               cwd=work, timeout=60)
                    results.append({
                        "product": name,
                        "status": "ok" if done.returncode == 0 and meta.returncode == 0
                        else "command_failed",
                        "wheel": built[name].name,
                        "command": " ".join(command),
                        "returncode": done.returncode,
                        "metadata_version": (meta.stdout or "").strip(),
                        "stdout": (done.stdout or "").strip()[-600:],
                        "stderr": ((done.stderr or "") + (meta.stderr or "")).strip()[-600:],
                    })
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)
    payload = {
        "schema": "ovo.install-check/1",
        "work_dir": str(work),
        "status": "PASS" if results and all(row["status"] == "ok" for row in results) else "FAIL",
        "products": results,
        "boundary": "只验证 wheel 构建、隔离安装和版本命令；不证明真实任务、外部服务或可选依赖可用。",
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("安装检查：%s" % payload["status"])
        for row in results:
            print("- %-8s %-16s %s" % (row.get("product"), row.get("status"),
                                       row.get("stdout") or row.get("stderr") or ""))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
