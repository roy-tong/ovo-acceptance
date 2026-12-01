"""Platform execution capability contract: search, read, publish, reply, readback.

An adapter declares what it can do and how it is authorized. Selection prefers
product evidence through ``rank``; runtime execution additionally requires an
installed, authorized, healthy route with reliable receipts. A declaration is
not a platform permission.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

SCHEMA = "ovo.platform-execution-profile/1"
SELECTION_SCHEMA = "ovo.platform-execution-selection/1"
KINDS = ("official_api", "host_connector", "external_service", "browser_attested")
CAPABILITIES = ("search", "read", "publish", "reply", "readback")
PREFERENCE = {kind: index for index, kind in enumerate(KINDS)}
BOUNDARY = "执行能力声明不是平台许可；发布、回复与回读仍需账号授权和平台规则"
RUNTIME_FIELDS = ("installed", "authorized", "platform_allowed", "healthy", "receipt_reliable")


def profile(adapter_id: str, kind: str, platform: str,
            capabilities: List[str], *, permission: str = "unknown",
            note: str = "", rank: Optional[int] = None,
            installed: Optional[bool] = None, authorized: Optional[bool] = None,
            platform_allowed: Optional[bool] = None, healthy: Optional[bool] = None,
            receipt_reliable: Optional[bool] = None,
            cost: Optional[float] = None) -> Dict[str, Any]:
    if kind not in KINDS:
        raise ValueError("unknown adapter kind: %s" % kind)
    caps = sorted({str(cap) for cap in capabilities})
    unknown = [cap for cap in caps if cap not in CAPABILITIES]
    if unknown:
        raise ValueError("unknown capabilities: %s" % ", ".join(unknown))
    if not caps:
        raise ValueError("adapter needs at least one capability")
    row = {"schema": SCHEMA, "adapter_id": str(adapter_id), "kind": kind,
           "platform": str(platform), "capabilities": caps,
           "permission": str(permission), "note": str(note),
           "boundary": BOUNDARY}
    if rank is not None:
        row["rank"] = int(rank)
    runtime = {"installed": installed, "authorized": authorized,
               "platform_allowed": platform_allowed, "healthy": healthy,
               "receipt_reliable": receipt_reliable}
    for key, value in runtime.items():
        if value is not None:
            row[key] = bool(value)
    if cost is not None:
        value = float(cost)
        if value < 0:
            raise ValueError("execution cost cannot be negative")
        row["cost"] = value
    return row


def _runtime_reasons(row: Dict[str, Any]) -> List[str]:
    reasons = []
    for key in RUNTIME_FIELDS:
        value = row.get(key)
        if value is False:
            reasons.append("not_" + key)
        elif value is not True:
            label = {"platform_allowed": "platform_permission", "healthy": "health",
                     "receipt_reliable": "receipt_reliability"}.get(key, key)
            reasons.append(label + "_unknown")
    return reasons


def select(profiles: List[Dict[str, Any]], required: List[str], *,
           execute: bool = False) -> Dict[str, Any]:
    wanted = {str(cap) for cap in required}
    unknown = [cap for cap in wanted if cap not in CAPABILITIES]
    if unknown:
        raise ValueError("unknown required capabilities: %s" % ", ".join(sorted(unknown)))
    capable = [row for row in profiles if wanted <= set(row.get("capabilities") or [])]
    ranked = any(isinstance(row.get("rank"), int) for row in capable)

    def order(row: Dict[str, Any]):
        rank = row.get("rank")
        if isinstance(rank, int):
            return (0, rank, PREFERENCE.get(row.get("kind"), 99),
                    str(row.get("adapter_id") or ""))
        return (1, 0, PREFERENCE.get(row.get("kind"), 99),
                str(row.get("adapter_id") or ""))

    capable.sort(key=order)
    executable = []
    unavailable = []
    for row in capable:
        reasons = _runtime_reasons(row)
        if reasons:
            unavailable.append({"adapter_id": str(row.get("adapter_id") or ""),
                                "reasons": reasons})
        else:
            executable.append(row)
    candidates = executable if execute else capable
    selected = candidates[0] if candidates else None
    return {
        "schema": SELECTION_SCHEMA,
        "selected": selected,
        "fallbacks": candidates[1:],
        "candidates": capable,
        "executable": executable if execute else [],
        "unavailable": unavailable,
        "mode": "execution" if execute else "planning",
        "missing": ([] if selected else sorted(wanted)),
        "considered": len(profiles),
        "ordering": ("product-ranked" if ranked else "family-default"),
        "boundary": BOUNDARY,
    }
