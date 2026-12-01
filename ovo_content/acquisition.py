"""Shared bounded HTTP acquisition, feed parsing and provenance records.

Products keep platform-specific authorization and normalization; this module
executes generic web/RSS/JSON fetches and owns the common record shape. A fetch
without an access basis is refused. A record is a raw observation, not an
evidence grade or a business conclusion.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, List
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from . import documents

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


def _fetched_at(value: str = "") -> str:
    return str(value or "").strip() or datetime.now(timezone.utc).isoformat()


def _fetch(url: str, *, adapter: str, source: str, access_basis: str,
           opener: Callable[..., Any] = urlopen, fetched_at: str = "",
           timeout: int = 30, max_bytes: int = 10 * 1024 * 1024,
           user_agent: str = "OVO-Lab-Acquisition/1") -> Dict[str, Any]:
    parsed = urlparse(str(url or ""))
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("only absolute HTTP(S) acquisition URLs are allowed")
    if not str(access_basis or "").strip():
        raise ValueError("access_basis is required; a fetch without an access basis is refused")
    request = Request(str(url), headers={"User-Agent": str(user_agent or "OVO-Lab-Acquisition/1")})
    with opener(request, timeout=timeout) as response:
        body = response.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise ValueError("acquisition response exceeds max_bytes")
        headers = getattr(response, "headers", {}) or {}
        content_type = str(headers.get("Content-Type") or "text/plain")
        final_url = str(response.geturl() if hasattr(response, "geturl") else url)
    charset = "utf-8"
    for part in content_type.split(";")[1:]:
        key, _, value = part.strip().partition("=")
        if key.lower() == "charset" and value:
            charset = value.strip(" \"'")
    text = body.decode(charset, errors="replace")
    return record(adapter=adapter, source=source or parsed.netloc, url=final_url,
                  fetched_at=_fetched_at(fetched_at), content=text,
                  access_basis=access_basis, content_type=content_type)


def fetch_web(url: str, *, access_basis: str, source: str = "",
              opener: Callable[..., Any] = urlopen, fetched_at: str = "",
              timeout: int = 30, max_bytes: int = 10 * 1024 * 1024) -> Dict[str, Any]:
    """Fetch a public/authorized web page and extract its readable body."""
    raw = _fetch(url, adapter="web-http", source=source, access_basis=access_basis,
                 opener=opener, fetched_at=fetched_at, timeout=timeout, max_bytes=max_bytes)
    parsed = documents.parse_web(raw["content"], source=raw["url"])
    raw["content"] = parsed["text"]
    raw["content_hash"] = _hash(raw["content"])
    raw["metadata"] = {"backend": parsed["backend"], "title": parsed["title"],
                       "tables": parsed["tables"]}
    return raw


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, names: tuple) -> str:
    for child in list(element):
        if _local_name(child.tag) in names:
            if _local_name(child.tag) == "link" and child.get("href"):
                return str(child.get("href") or "").strip()
            return "".join(child.itertext()).strip()
    return ""


def parse_feed(text: str, *, source: str = "") -> Dict[str, Any]:
    """Parse RSS 2.0 or Atom into a small source-neutral feed projection."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("invalid RSS/Atom feed: %s" % exc)
    root_name = _local_name(root.tag)
    if root_name == "rss":
        channel = next((node for node in root.iter() if _local_name(node.tag) == "channel"), None)
        if channel is None:
            raise ValueError("RSS feed has no channel")
        entries = [node for node in list(channel) if _local_name(node.tag) == "item"]
    elif root_name == "feed":
        channel = root
        entries = [node for node in list(channel) if _local_name(node.tag) == "entry"]
    else:
        raise ValueError("document is not an RSS/Atom feed")
    items = []
    for entry in entries:
        published = _child_text(entry, ("pubdate", "published", "updated", "date"))
        if published and _local_name(next((node.tag for node in list(entry)
                                          if "".join(node.itertext()).strip() == published), "")) == "pubdate":
            try:
                published = parsedate_to_datetime(published).isoformat()
            except (TypeError, ValueError):
                pass
        items.append({"title": _child_text(entry, ("title",)),
                      "url": _child_text(entry, ("link", "guid", "id")),
                      "summary": _child_text(entry, ("description", "summary", "content")),
                      "published_at": published,
                      "author": _child_text(entry, ("author", "creator")),
                      "categories": ["".join(node.itertext()).strip() or str(node.get("term") or "")
                                     for node in list(entry) if _local_name(node.tag) == "category"]})
    return {"title": _child_text(channel, ("title",)), "source": source,
            "items": items}


def fetch_rss(url: str, *, access_basis: str, source: str = "",
              opener: Callable[..., Any] = urlopen, fetched_at: str = "",
              timeout: int = 30, max_bytes: int = 10 * 1024 * 1024) -> Dict[str, Any]:
    """Fetch and parse one explicitly authorized/public RSS or Atom feed."""
    raw = _fetch(url, adapter="rss-http", source=source, access_basis=access_basis,
                 opener=opener, fetched_at=fetched_at, timeout=timeout, max_bytes=max_bytes)
    feed = parse_feed(raw["content"], source=source)
    raw["metadata"] = feed
    return raw


def fetch_json(url: str, *, access_basis: str, source: str = "",
               opener: Callable[..., Any] = urlopen, fetched_at: str = "",
               timeout: int = 30, max_bytes: int = 16 * 1024 * 1024,
               user_agent: str = "OVO-Lab-Acquisition/1") -> Dict[str, Any]:
    """Fetch a registered JSON endpoint without changing its evidence status."""
    raw = _fetch(url, adapter="json-http", source=source, access_basis=access_basis,
                 opener=opener, fetched_at=fetched_at, timeout=timeout,
                 max_bytes=max_bytes, user_agent=user_agent)
    try:
        value = json.loads(raw["content"])
    except json.JSONDecodeError as exc:
        raise ValueError("invalid JSON acquisition response: %s" % exc)
    raw["metadata"] = {"value": value}
    return raw
