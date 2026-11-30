"""Load family contracts and validate content documents with the family validator.

The acceptance layer already owns the small JSON-Schema subset used by every
family contract. This module reuses `ovo_acceptance.model.validate_instance`
instead of growing a second validator with slightly different semantics.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from ovo_acceptance import model

from .contracts import SCHEMA_FILES

_CACHE: Dict[str, Dict[str, Any]] = {}


def contracts_dir() -> Path:
    source = Path(__file__).resolve().parent.parent / "contracts"
    if source.is_dir():
        return source
    return Path(__file__).resolve().parent / "contracts"


def load_schema(uri: str) -> Dict[str, Any]:
    if uri not in SCHEMA_FILES:
        raise ValueError("unknown content schema: %s (use %s)"
                         % (uri, ", ".join(sorted(SCHEMA_FILES))))
    if uri not in _CACHE:
        path = contracts_dir() / SCHEMA_FILES[uri]
        _CACHE[uri] = json.loads(path.read_text(encoding="utf-8"))
    return _CACHE[uri]


def validate(doc: Any, uri: str) -> List[Dict[str, str]]:
    if not isinstance(doc, dict):
        return [{"code": "TYPE", "path": "$", "message": "expected object"}]
    declared = doc.get("schema")
    if declared != uri:
        return [{"code": "SCHEMA", "path": "schema",
                 "message": "expected %r, got %r" % (uri, declared)}]
    return model.validate_instance(doc, load_schema(uri))


def require(doc: Any, uri: str) -> Dict[str, Any]:
    errors = validate(doc, uri)
    if errors:
        raise ValueError("document does not satisfy %s: %s" % (uri, errors))
    return doc
