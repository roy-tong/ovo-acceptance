"""Real-task intake with consent, authorization and redaction gates."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

SCHEMA = "ovo.eval-real-task-intake/1"
SENSITIVITY = ("private", "redacted", "public")
ALLOWED_USE = ("evaluation_only", "open_benchmark")
CHECKLIST = ("names_removed", "contacts_removed", "credentials_removed", "accounts_removed")


def _error(code: str, path: str, message: str) -> Dict[str, str]:
    return {"code": code, "path": path, "message": message}


def validate(doc: Dict[str, Any]) -> List[Dict[str, str]]:
    errors: List[Dict[str, str]] = []
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return [_error("SCHEMA", "schema", "must be %s" % SCHEMA)]
    for key in ("intake_id", "created_by", "consent_ref", "summary"):
        if not isinstance(doc.get(key), str) or not doc[key].strip():
            errors.append(_error("TEXT", key, "must be non-empty"))
    if doc.get("sensitivity") not in SENSITIVITY:
        errors.append(_error("SENSITIVITY", "sensitivity", "unknown sensitivity"))
    if doc.get("allowed_use") not in ALLOWED_USE:
        errors.append(_error("ALLOWED_USE", "allowed_use", "unknown allowed use"))
    if not isinstance(doc.get("source_refs"), list) or not doc["source_refs"]:
        errors.append(_error("SOURCES", "source_refs", "must be non-empty"))
    authorization = doc.get("authorization_refs")
    if not isinstance(authorization, list):
        errors.append(_error("AUTHORIZATION", "authorization_refs", "must be an array"))
    if doc.get("external_writes") is True and not authorization:
        errors.append(_error("AUTHORIZATION", "authorization_refs",
                             "external writes need an authorization ref"))
    checklist = doc.get("redaction_checklist")
    if not isinstance(checklist, dict):
        errors.append(_error("REDACTION", "redaction_checklist", "must be an object"))
    else:
        for key in CHECKLIST:
            if not isinstance(checklist.get(key), bool):
                errors.append(_error("REDACTION", "redaction_checklist." + key,
                                     "must be boolean"))
    if doc.get("contains_credentials") is not False:
        errors.append(_error("CREDENTIALS", "contains_credentials",
                             "credentials must be removed before intake"))
    if doc.get("allowed_use") == "open_benchmark":
        if doc.get("sensitivity") == "private":
            errors.append(_error("PUBLIC_PRIVATE", "sensitivity",
                                 "a private intake cannot be an open benchmark"))
        if isinstance(checklist, dict) and not all(checklist.get(key) is True
                                                   for key in CHECKLIST):
            errors.append(_error("PUBLIC_REDACTION", "redaction_checklist",
                                 "open benchmark intake needs the full redaction checklist"))
    return errors


def create(*, created_by: str, summary: str, consent_ref: str,
           source_refs: List[str], authorization_refs: List[str],
           sensitivity: str = "private", allowed_use: str = "evaluation_only",
           external_writes: bool = False,
           redaction_checklist: Dict[str, bool] = None,
           products: List[str] = None) -> Dict[str, Any]:
    if re.search(r"(?i)(password|api[_-]?key|secret|cookie|bearer\s+[a-z0-9])", summary):
        raise ValueError("summary looks like it contains credentials; remove them first")
    doc = {
        "schema": SCHEMA,
        "intake_id": "INTAKE-%s" % uuid.uuid4().hex[:10],
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "created_by": created_by,
        "summary": summary,
        "consent_ref": consent_ref,
        "source_refs": list(source_refs),
        "authorization_refs": list(authorization_refs),
        "sensitivity": sensitivity,
        "allowed_use": allowed_use,
        "external_writes": bool(external_writes),
        "products": list(products or []),
        "contains_credentials": False,
        "redaction_checklist": redaction_checklist or {
            key: False for key in CHECKLIST},
        "boundary": "Local intake record only. It is not a benchmark case until "
                    "authorization and redaction are reviewed.",
    }
    errors = validate(doc)
    if errors:
        raise ValueError("invalid intake: %s: %s" % (errors[0]["path"], errors[0]["message"]))
    return doc


def write(doc: Dict[str, Any], out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("%s.json" % doc["intake_id"])
    if path.exists():
        raise FileExistsError("intake already exists: %s" % path)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


__all__ = ["SCHEMA", "SENSITIVITY", "ALLOWED_USE", "CHECKLIST", "validate",
           "create", "write"]
