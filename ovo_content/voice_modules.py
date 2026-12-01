"""Load independently versioned My Voice modules from its manifest."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

SCHEMA = "ovo.voice-capabilities/1"
MANIFEST_SCHEMA = "my-voice.modules/1"
MODULES = ("voice_profile", "writing_engine", "creative_direction", "document_renderer")
BOUNDARY = "能力发现不等于已接入；按需加载单个模块，不复制凭据或私人记忆"


def _home(home=None) -> Optional[Path]:
    for value in (home, os.environ.get("OVO_MYVOICE_HOME"),
                  os.environ.get("MYVOICE_HOME")):
        if value:
            path = Path(value).expanduser()
            if path.is_dir():
                return path
    for candidate in (
        Path.home() / ".agents" / "skills" / "my-voice",
        Path.home() / "Documents" / "AI 工作台" / "05-工具中心" / "skills" / "my-voice",
    ):
        if candidate.is_dir():
            return candidate
    return None


def _manifest(home: Path) -> Dict[str, Any]:
    path = home / "manifest.json"
    if not path.is_file():
        raise ValueError("My Voice manifest.json is required")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != MANIFEST_SCHEMA:
        raise ValueError("My Voice manifest schema must be %s" % MANIFEST_SCHEMA)
    if not str(data.get("version") or "").strip():
        raise ValueError("My Voice manifest version is required")
    modules = data.get("modules")
    if not isinstance(modules, dict):
        raise ValueError("My Voice manifest modules must be an object")
    return data


def _entry(home: Path, spec: Dict[str, Any]) -> Path:
    if not isinstance(spec, dict):
        raise ValueError("module declaration must be an object")
    for key in ("version", "entry"):
        if not str(spec.get(key) or "").strip():
            raise ValueError("module %s is required" % key)
    for key in ("inputs", "outputs"):
        if not isinstance(spec.get(key), list):
            raise ValueError("module %s must be an array" % key)
    root = home.resolve()
    path = (home / str(spec["entry"])).resolve()
    if root != path and root not in path.parents:
        raise ValueError("module entry must stay inside My Voice home")
    if not path.is_file():
        raise ValueError("module entry does not exist: %s" % spec["entry"])
    return path


def discover(home=None) -> Dict[str, Any]:
    root = _home(home)
    if root is None:
        return {"schema": SCHEMA, "home": "", "version": "", "modules": {},
                "available": {name: False for name in MODULES},
                "missing": list(MODULES), "reason": "My Voice home not found",
                "boundary": BOUNDARY}
    try:
        manifest = _manifest(root)
        declarations = manifest["modules"]
        modules = {}
        for name in MODULES:
            spec = declarations.get(name)
            if spec is None:
                continue
            entry = _entry(root, spec)
            modules[name] = {"version": str(spec["version"]), "entry": str(entry),
                             "inputs": list(spec["inputs"]), "outputs": list(spec["outputs"])}
    except (OSError, ValueError) as exc:
        return {"schema": SCHEMA, "home": str(root), "version": "", "modules": {},
                "available": {name: False for name in MODULES},
                "missing": list(MODULES), "reason": str(exc), "boundary": BOUNDARY}
    return {"schema": SCHEMA, "home": str(root), "version": str(manifest["version"]),
            "modules": modules,
            "available": {name: name in modules for name in MODULES},
            "missing": [name for name in MODULES if name not in modules],
            "boundary": BOUNDARY}


def load_module(name: str, home=None) -> str:
    if name not in MODULES:
        raise ValueError("unknown My Voice module: %s" % name)
    found = discover(home)
    if name not in found["modules"]:
        raise ValueError("My Voice module %s is unavailable: %s" %
                         (name, found.get("reason") or "not declared"))
    return Path(found["modules"][name]["entry"]).read_text(encoding="utf-8")
