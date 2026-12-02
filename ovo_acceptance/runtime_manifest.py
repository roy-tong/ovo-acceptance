"""Identity of modules actually loaded by the current Python process."""
from __future__ import annotations

import copy
import hashlib
import importlib.metadata
import os
import platform
import re
import subprocess
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "ovo.runtime-manifest/1"
BOUNDARY = ("记录当前进程实际加载的模块与显式提供的宿主观察；"
            "Skill 发现不等于宿主已加载，未知身份不猜测")


def _git(root: Path, *arguments: str) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *arguments],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _source_state(path: Optional[Path]) -> Dict[str, Any]:
    state: Dict[str, Any] = {
        "source_commit": None,
        "source_dirty": None,
        "source_root": None,
    }
    if path is None or not path.is_file():
        return state
    root_text = _git(path.parent, "rev-parse", "--show-toplevel")
    if not root_text:
        return state
    root = Path(root_text).resolve()
    try:
        relative = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return state
    if _git(root, "ls-files", "--error-unmatch", "--", relative) is None:
        return state
    state["source_root"] = str(root)
    commit = _git(root, "rev-parse", "HEAD")
    if commit and re.fullmatch(r"[0-9a-f]{40}", commit):
        state["source_commit"] = commit
    status = _git(root, "status", "--porcelain", "--untracked-files=all")
    if status is not None:
        state["source_dirty"] = bool(status)
    return state


def _distribution_candidates(top_level: str) -> List[str]:
    try:
        mapping = importlib.metadata.packages_distributions
    except AttributeError:
        mapping = None
    if mapping is not None:
        try:
            return list(mapping().get(top_level, []))
        except (OSError, ValueError):
            return []
    candidates = set()
    try:
        installed = importlib.metadata.distributions()
    except (OSError, ValueError):
        return []
    for distribution in installed:
        try:
            names = (distribution.read_text("top_level.txt") or "").split()
            name = str(distribution.metadata["Name"] or "").strip()
        except (KeyError, OSError, ValueError):
            continue
        if top_level in names and name:
            candidates.add(name)
    return sorted(candidates)


def _distribution_owns_path(name: str, path: Optional[Path]) -> bool:
    if path is None:
        return False
    try:
        installed = importlib.metadata.distribution(name)
        files = installed.files
    except (importlib.metadata.PackageNotFoundError, OSError, ValueError):
        return False
    if not files:
        return False
    resolved = path.resolve()
    for entry in files:
        try:
            if Path(installed.locate_file(entry)).resolve() == resolved:
                return True
        except (OSError, ValueError):
            continue
    return False


def _distribution(module: types.ModuleType, requested: Optional[str],
                  path: Optional[Path]) -> Dict[str, Any]:
    name = str(requested).strip() if requested is not None else ""
    if not name and requested is None:
        candidates = _distribution_candidates(module.__name__.partition(".")[0])
        if len(candidates) == 1:
            name = str(candidates[0])
    version = None
    if name and _distribution_owns_path(name, path):
        try:
            version = importlib.metadata.version(name)
        except (importlib.metadata.PackageNotFoundError, OSError, ValueError):
            pass
    else:
        name = ""
    return {"distribution": name or None, "distribution_version": version or None}


def module_record(module: types.ModuleType, distribution: Optional[str] = None,
                  artifact_path: Any = None) -> Dict[str, Any]:
    """Describe one loaded module object; never resolve a supplied import string.

    ``artifact_path`` is an explicit fallback for loaders that do not expose
    ``module.__file__``. A present module file always remains the identity source.
    """
    if not isinstance(module, types.ModuleType):
        raise TypeError("module must be the actual loaded module object")
    raw_path = getattr(module, "__file__", None) or artifact_path
    path = Path(os.fspath(raw_path)).expanduser().resolve() if raw_path else None
    source_sha256 = None
    if path is not None and path.is_file():
        try:
            source_sha256 = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            pass
    record = {
        "module": module.__name__,
        "path": str(path) if path is not None else None,
        "source_sha256": source_sha256,
        **_distribution(module, distribution, path),
        **_source_state(path),
    }
    record["unknowns"] = sorted(key for key, value in record.items() if value is None)
    return record


def _host_record(host: Any) -> Dict[str, Any]:
    if isinstance(host, dict):
        record = copy.deepcopy(host)
    else:
        record = {"name": str(host).strip() or None}
    record.setdefault("name", None)
    record.setdefault("skill_loaded", None)
    unknowns = record.get("unknowns")
    values = list(unknowns) if isinstance(unknowns, list) else []
    values.extend(key for key in ("name", "skill_loaded") if record.get(key) is None)
    record["unknowns"] = sorted(set(values))
    return record


def build(product: str, release: str, modules: Any, host: Any,
          capabilities: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build a runtime manifest from loaded module objects and observed host data."""
    if not isinstance(modules, (list, tuple)):
        modules = list(modules)
    return {
        "schema": SCHEMA,
        "product": str(product),
        "release": str(release),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "process": {
            "pid": os.getpid(),
            "executable": str(Path(sys.executable).resolve()),
        },
        "runtime": {
            "implementation": platform.python_implementation(),
            "python_version": platform.python_version(),
            "platform": sys.platform,
        },
        "host": _host_record(host),
        "modules": [module_record(module) for module in modules],
        "capabilities": copy.deepcopy(capabilities) if capabilities is not None else {},
        "boundary": BOUNDARY,
    }


__all__ = ["SCHEMA", "BOUNDARY", "module_record", "build"]
