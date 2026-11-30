"""Load and validate the family research-source registry.

Askovo owns research collection. This registry records what may be collected,
with which access mode, under which terms, and which product uses it. It is a
reviewed table, not a collector: blocked entries stay blocked.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import schema
from .contracts import SOURCE_REGISTRY_SCHEMA


class ResearchError(ValueError):
    pass


def registry_path() -> Path:
    source = Path(__file__).resolve().parent.parent / "knowledge" / "research" / "registry.json"
    if source.is_file():
        return source
    return Path(__file__).resolve().parent / "knowledge" / "research" / "registry.json"


def load_registry(path: Optional[str] = None) -> Dict[str, Any]:
    target = Path(path) if path else registry_path()
    return json.loads(target.read_text(encoding="utf-8"))


def validate_registry(doc: Any) -> List[str]:
    if not isinstance(doc, dict):
        return ["registry must be an object"]
    errors = ["%s: %s" % (item.get("path"), item.get("message"))
              for item in schema.validate(doc, SOURCE_REGISTRY_SCHEMA)]
    if errors:
        return errors
    seen = set()
    for index, source in enumerate(doc["sources"]):
        source_id = source["source_id"]
        if source_id in seen:
            errors.append("sources[%d].source_id %r is duplicated" % (index, source_id))
        seen.add(source_id)
        if source["status"] == "blocked" and "supported" in source["notes"].lower():
            errors.append("%s is blocked but its notes read as supported" % source_id)
    return errors


def require_registry(doc: Any) -> Dict[str, Any]:
    errors = validate_registry(doc)
    if errors:
        raise ResearchError("invalid source registry: %s" % errors)
    return doc


def source_ids(doc: Dict[str, Any]) -> List[str]:
    return sorted(source["source_id"] for source in doc["sources"])


def coverage(doc: Dict[str, Any], product: str) -> List[Dict[str, Any]]:
    return [source for source in doc["sources"] if product in source["product_refs"]]


def digest(doc: Dict[str, Any]) -> str:
    canonical = json.dumps(doc, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()
