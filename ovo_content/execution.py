"""Platform execution capability contract: search, read, publish, reply, readback.

An adapter declares what it can do and how it is authorized. Selection prefers
official APIs, then host connectors, then external services, then attested
browser sessions. A declaration is not a platform permission.
"""
from __future__ import annotations

from typing import Any, Dict, List

SCHEMA = "ovo.platform-execution-profile/1"
SELECTION_SCHEMA = "ovo.platform-execution-selection/1"
KINDS = ("official_api", "host_connector", "external_service", "browser_attested")
CAPABILITIES = ("search", "read", "publish", "reply", "readback")
PREFERENCE = {kind: index for index, kind in enumerate(KINDS)}
BOUNDARY = "执行能力声明不是平台许可；发布、回复与回读仍需账号授权和平台规则"


def profile(adapter_id: str, kind: str, platform: str,
            capabilities: List[str], *, permission: str = "unknown",
            note: str = "") -> Dict[str, Any]:
    if kind not in KINDS:
        raise ValueError("unknown adapter kind: %s" % kind)
    caps = sorted({str(cap) for cap in capabilities})
    unknown = [cap for cap in caps if cap not in CAPABILITIES]
    if unknown:
        raise ValueError("unknown capabilities: %s" % ", ".join(unknown))
    if not caps:
        raise ValueError("adapter needs at least one capability")
    return {"schema": SCHEMA, "adapter_id": str(adapter_id), "kind": kind,
            "platform": str(platform), "capabilities": caps,
            "permission": str(permission), "note": str(note),
            "boundary": BOUNDARY}


def select(profiles: List[Dict[str, Any]], required: List[str]) -> Dict[str, Any]:
    wanted = {str(cap) for cap in required}
    unknown = [cap for cap in wanted if cap not in CAPABILITIES]
    if unknown:
        raise ValueError("unknown required capabilities: %s" % ", ".join(sorted(unknown)))
    capable = [row for row in profiles if wanted <= set(row.get("capabilities") or [])]
    capable.sort(key=lambda row: (PREFERENCE.get(row.get("kind"), 99),
                                  str(row.get("adapter_id") or "")))
    selected = capable[0] if capable else None
    return {
        "schema": SELECTION_SCHEMA,
        "selected": selected,
        "fallbacks": capable[1:],
        "missing": ([] if selected else sorted(wanted)),
        "boundary": BOUNDARY,
    }
