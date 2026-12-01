"""Discover the four My Voice modules without loading the whole skill.

Discovery is not integration: a module being present does not mean a product
has adopted it, and nothing here copies credentials or private memory.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

SCHEMA = "ovo.voice-capabilities/1"
MODULES = ("voice_profile", "writing_engine", "creative_direction", "document_renderer")
BOUNDARY = "能力发现不等于已接入；按需加载单个模块，不复制凭据或私人记忆"


def _home(home=None) -> Path | None:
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


def discover(home=None) -> Dict[str, Any]:
    root = _home(home)
    if root is None:
        return {"schema": SCHEMA, "home": "",
                "available": {name: False for name in MODULES},
                "missing": list(MODULES), "boundary": BOUNDARY}
    names = " ".join(sorted(path.name.lower() for path in root.rglob("*"))).lower()
    available = {
        "voice_profile": "voice" in names or "profile" in names,
        "writing_engine": (root / "SKILL.md").is_file() or "writing" in names,
        "creative_direction": "creative" in names or "design" in names,
        "document_renderer": (root / "registry" / "render_deck.py").is_file(),
    }
    return {"schema": SCHEMA, "home": str(root), "available": available,
            "missing": [name for name in MODULES if not available[name]],
            "boundary": BOUNDARY}
