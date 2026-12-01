"""Shared acquisition record and source-registry validation.

Adapters do the platform-specific fetch; this module owns the record shape,
provenance and the rule that a fetch without an access basis is refused. A
record is a raw observation, not an evidence grade or a business conclusion.
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List

SCHEMA = "ovo.acquisition-record/1"
ADAPTER_SCHEMA = "ovo.acquisition-adapter/1"
REGISTRY_CHECK_SCHEMA = "ovo.source-registry-check/1"
BOUNDARY = "采集记录是原始观察，不是证据等级、需求判断或业务结论"
REGISTRY_BOUNDARY = "登记校验只检查结构；平台权限、授权与数据资格仍需各自门禁"


def _hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def record(*, adapter: str, source: str, url: str, fetched_at: str,
           content: str, access_basis: str,
           content_type: str = "text/plain", raw_snapshot_ref: str = "",
           metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if not str(access_basis or "").strip():
        raise ValueError("access_basis is required; a fetch without an access basis is refused")
    text = str(content or "")
    return {
        "schema": SCHEMA,
        "adapter": str(adapter),
        "source": str(source),
        "url": str(url),
        "fetched_at": str(fetched_at),
        "content_hash": _hash(text),
        "content": text,
        "content_type": str(content_type),
        "access_basis": str(access_basis),
        "raw_snapshot_ref": str(raw_snapshot_ref),
        "metadata": metadata or {},
        "boundary": BOUNDARY,
    }


def adapter(adapter_id: str, platform: str, modes: List[str], *,
            status: str = "supported", note: str = "") -> Dict[str, Any]:
    modes = [str(mode) for mode in modes]
    if not modes:
        raise ValueError("adapter needs at least one access mode")
    if status not in ("supported", "limited", "blocked"):
        raise ValueError("adapter status must be supported, limited or blocked")
    return {"schema": ADAPTER_SCHEMA, "adapter_id": str(adapter_id),
            "platform": str(platform), "modes": modes, "status": status,
            "note": str(note), "boundary": BOUNDARY}


def validate_registry(document: Dict[str, Any]) -> Dict[str, Any]:
    """Validate the shared research source registry; blocked stays disabled."""
    sources = document.get("sources") if isinstance(document, dict) else None
    if not isinstance(sources, list) or not sources:
        raise ValueError("source registry needs a non-empty sources array")
    seen = set()
    counts = {"supported": 0, "limited": 0, "blocked": 0}
    for row in sources:
        if not isinstance(row, dict):
            raise ValueError("each source must be an object")
        source_id = str(row.get("source_id") or "").strip()
        if not source_id:
            raise ValueError("source.source_id is required")
        if source_id in seen:
            raise ValueError("duplicate source_id: %s" % source_id)
        seen.add(source_id)
        status = str(row.get("status") or "")
        if status not in counts:
            raise ValueError("source %s has unknown status: %s" % (source_id, status))
        if status == "blocked" and row.get("enabled") is True:
            raise ValueError("blocked source %s cannot be enabled" % source_id)
        modes = row.get("access_modes")
        if not isinstance(modes, list) or not modes:
            raise ValueError("source %s needs access_modes" % source_id)
        if not row.get("product_refs"):
            raise ValueError("source %s needs product_refs" % source_id)
        counts[status] += 1
    return {"schema": REGISTRY_CHECK_SCHEMA, "sources": len(sources), **counts,
            "boundary": REGISTRY_BOUNDARY}
