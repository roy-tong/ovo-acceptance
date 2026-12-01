"""Discover document/deck renderers available on this machine.

Discovery only reports whether a renderer command exists. It does not claim a
template, theme or visual quality, and it never installs anything.
"""
from __future__ import annotations

import shutil
from typing import Any, Dict

SCHEMA = "ovo.render-profile/1"
BOUNDARY = "只发现本机是否有该渲染器；不声明模板、主题或视觉质量，也不自动安装"

RENDERERS = {
    "slidev": {"command": "slidev", "output": "html", "kind": "dynamic_html_deck"},
    "presenton": {"command": "presenton", "output": "pptx", "kind": "ai_deck"},
    "typst": {"command": "typst", "output": "pdf", "kind": "typeset_document"},
    "pandoc": {"command": "pandoc", "output": "docx", "kind": "document_convert"},
}


def discover(which=None) -> Dict[str, Any]:
    which = which or shutil.which
    renderers = {}
    for name, spec in RENDERERS.items():
        command = which(spec["command"])
        renderers[name] = {**spec, "installed": bool(command),
                           "command_path": str(command or "")}
    return {
        "schema": SCHEMA,
        "renderers": renderers,
        "available": sorted(name for name, row in renderers.items() if row["installed"]),
        "missing": sorted(name for name, row in renderers.items() if not row["installed"]),
        "boundary": BOUNDARY,
    }
