"""Platform execution capability contract: search, read, publish, reply, readback.

An adapter declares what it can do and how it is authorized. Selection prefers
official APIs, then host connectors, then external services, then attested
browser sessions. A declaration is not a platform permission.

产品可以给 ``rank``：当它用自己的实测证据（某平台 API 写入未验证、浏览器
会话已跑通）排出的顺序和家族默认偏好不一致时，产品顺序优先，家族偏好只在
没有 rank 的适配器之间起作用。家族层不替产品判定哪条通道真能跑。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

SCHEMA = "ovo.platform-execution-profile/1"
SELECTION_SCHEMA = "ovo.platform-execution-selection/1"
KINDS = ("official_api", "host_connector", "external_service", "browser_attested")
CAPABILITIES = ("search", "read", "publish", "reply", "readback")
PREFERENCE = {kind: index for index, kind in enumerate(KINDS)}
BOUNDARY = "执行能力声明不是平台许可；发布、回复与回读仍需账号授权和平台规则"


def profile(adapter_id: str, kind: str, platform: str,
            capabilities: List[str], *, permission: str = "unknown",
            note: str = "", rank: Optional[int] = None) -> Dict[str, Any]:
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
        # 产品给出的实测顺序；只影响候选排序，不改变能力声明本身。
        row["rank"] = int(rank)
    return row


def select(profiles: List[Dict[str, Any]], required: List[str]) -> Dict[str, Any]:
    wanted = {str(cap) for cap in required}
    unknown = [cap for cap in wanted if cap not in CAPABILITIES]
    if unknown:
        raise ValueError("unknown required capabilities: %s" % ", ".join(sorted(unknown)))
    capable = [row for row in profiles if wanted <= set(row.get("capabilities") or [])]
    ranked = any(isinstance(row.get("rank"), int) for row in capable)

    def order(row: Dict[str, Any]):
        # 有 rank 的产品顺序永远排在前面；没有 rank 的按家族偏好。
        rank = row.get("rank")
        if isinstance(rank, int):
            return (0, rank, PREFERENCE.get(row.get("kind"), 99),
                    str(row.get("adapter_id") or ""))
        return (1, 0, PREFERENCE.get(row.get("kind"), 99),
                str(row.get("adapter_id") or ""))

    capable.sort(key=order)
    selected = capable[0] if capable else None
    return {
        "schema": SELECTION_SCHEMA,
        "selected": selected,
        "fallbacks": capable[1:],
        "missing": ([] if selected else sorted(wanted)),
        "considered": len(profiles),
        "ordering": ("product-ranked" if ranked else "family-default"),
        "boundary": BOUNDARY,
    }
