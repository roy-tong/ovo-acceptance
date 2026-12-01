"""Probe whether the official MCP Python SDK is installed.

The probe is a compatibility input, not a replacement decision: it reports the
local package and a few top-level features. Cross-host compatibility still
needs real runs, and the lightweight MCP stays available.
"""
from __future__ import annotations

from typing import Any, Dict

SCHEMA = "ovo.mcp-sdk-probe/1"
BOUNDARY = "探测只报告本机是否安装官方 SDK；不声明跨宿主兼容，也不替换现有轻量 MCP"


def probe() -> Dict[str, Any]:
    try:
        import mcp  # type: ignore
    except ImportError:
        return {"schema": SCHEMA, "installed": False, "version": "",
                "features": [], "boundary": BOUNDARY}
    version = str(getattr(mcp, "__version__", "") or "")
    features = sorted(name for name in ("server", "client", "types", "shared")
                      if hasattr(mcp, name))
    return {"schema": SCHEMA, "installed": True, "version": version,
            "features": features, "boundary": BOUNDARY}
