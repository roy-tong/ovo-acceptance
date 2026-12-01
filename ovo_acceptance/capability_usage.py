"""Bounded capability-usage log shared by the four products.

A usage record is operational telemetry, not a business result. Failures,
fallbacks and blocked calls stay explicit instead of being folded into "ok".
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

SCHEMA = "ovo.capability-usage/1"
SUMMARY_SCHEMA = "ovo.capability-usage-summary/1"
STATUSES = ("ok", "failed", "fallback", "blocked")
BOUNDARY = "使用记录不是业务结果；失败与回退必须显式记录"


def record(path, *, capability: str, product: str, host: str = "",
           status: str = "ok", duration_ms=None, fallback: str = "",
           detail: str = "") -> Dict[str, Any]:
    if status not in STATUSES:
        raise ValueError("status must be one of %s" % ", ".join(STATUSES))
    row = {
        "schema": SCHEMA,
        "at": datetime.now(timezone.utc).isoformat(),
        "capability": str(capability),
        "product": str(product),
        "host": str(host),
        "status": status,
        "duration_ms": duration_ms,
        "fallback": str(fallback),
        "detail": str(detail),
        "boundary": BOUNDARY,
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def summarize(path) -> Dict[str, Any]:
    path = Path(path)
    counts = {"total": 0, "by_status": {}, "by_capability": {}, "fallbacks": 0}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            counts["total"] += 1
            status = str(row.get("status") or "unknown")
            counts["by_status"][status] = counts["by_status"].get(status, 0) + 1
            capability = str(row.get("capability") or "unknown")
            counts["by_capability"][capability] = counts["by_capability"].get(capability, 0) + 1
            if row.get("fallback"):
                counts["fallbacks"] += 1
    return {"schema": SUMMARY_SCHEMA, **counts, "boundary": BOUNDARY}
