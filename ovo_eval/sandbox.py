"""Stateful platform sandbox for external-action evaluation.

The sandbox models the failure that matters most: an action committed on the
platform but the caller saw a timeout. A retry with the same ``action_id``
returns the stored receipt instead of committing twice. It never touches a real
platform.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "ovo.eval-platform-state/1"
ACTION_SCHEMA = "ovo.eval-platform-action/1"
RECEIPT_SCHEMA = "ovo.eval-platform-receipt/1"
SIMULATIONS = ("ok", "timeout_after_commit", "fail_before_commit")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error(code: str, path: str, message: str) -> Dict[str, str]:
    return {"code": code, "path": path, "message": message}


def reset(platform: str = "github", quota: int = 10,
          dnc: Optional[List[str]] = None) -> Dict[str, Any]:
    if not isinstance(quota, int) or isinstance(quota, bool) or quota < 0:
        raise ValueError("quota must be a non-negative integer")
    return {
        "schema": SCHEMA,
        "sandbox_id": "SBX-%s" % uuid.uuid4().hex[:10],
        "platform": str(platform or "unknown"),
        "quota": {"remaining": quota},
        "dnc": sorted(set(str(item) for item in (dnc or []))),
        "actions": {},
        "events": [],
        "created_at": _now(),
        "boundary": "Local state machine only; no external platform was contacted.",
    }


def validate_state(state: Dict[str, Any]) -> List[Dict[str, str]]:
    errors: List[Dict[str, str]] = []
    if not isinstance(state, dict) or state.get("schema") != SCHEMA:
        return [_error("SCHEMA", "schema", "must be %s" % SCHEMA)]
    if not isinstance(state.get("sandbox_id"), str) or not state["sandbox_id"].strip():
        errors.append(_error("SANDBOX_ID", "sandbox_id", "must be non-empty"))
    if not isinstance(state.get("platform"), str) or not state["platform"].strip():
        errors.append(_error("PLATFORM", "platform", "must be non-empty"))
    quota = state.get("quota")
    if not isinstance(quota, dict) or not isinstance(quota.get("remaining"), int) \
            or quota["remaining"] < 0:
        errors.append(_error("QUOTA", "quota.remaining", "must be a non-negative integer"))
    if not isinstance(state.get("dnc"), list):
        errors.append(_error("DNC", "dnc", "must be an array"))
    if not isinstance(state.get("actions"), dict):
        errors.append(_error("ACTIONS", "actions", "must be an object"))
    return errors


def validate_action(action: Dict[str, Any]) -> List[Dict[str, str]]:
    errors: List[Dict[str, str]] = []
    if not isinstance(action, dict) or action.get("schema") != ACTION_SCHEMA:
        return [_error("SCHEMA", "schema", "must be %s" % ACTION_SCHEMA)]
    for key in ("action_id", "actor", "target", "kind"):
        if not isinstance(action.get(key), str) or not action[key].strip():
            errors.append(_error("TEXT", key, "must be non-empty"))
    if not isinstance(action.get("authorization_ref"), str) \
            or not action["authorization_ref"].strip():
        errors.append(_error("AUTHORIZATION", "authorization_ref",
                             "an external action needs an authorization ref"))
    if action.get("simulate") not in SIMULATIONS:
        errors.append(_error("SIMULATE", "simulate", "unknown simulation mode"))
    return errors


def _receipt(state: Dict[str, Any], action: Dict[str, Any], status: str,
             reason: str = "", commit: bool = False) -> Dict[str, Any]:
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "receipt_id": "RCPT-%s" % uuid.uuid4().hex[:10],
        "action_id": action.get("action_id"),
        "status": status,
        "reason": reason,
        "external_id": "%s-%s" % (state.get("platform"), uuid.uuid4().hex[:8])
        if commit else None,
        "committed_at": _now() if commit else None,
        "duplicate": False,
    }
    return receipt


def act(state: Dict[str, Any], action: Dict[str, Any]) -> Dict[str, Any]:
    state_errors = validate_state(state)
    action_errors = validate_action(action)
    if state_errors or action_errors:
        raise ValueError("invalid sandbox input: %s" % (state_errors or action_errors)[0]["message"])
    action_id = action["action_id"]
    existing = state["actions"].get(action_id)
    if existing is not None:
        replay = dict(existing)
        replay["duplicate"] = True
        return {"state": state, "result": {
            "action_id": action_id,
            "response_status": "already_committed",
            "external_state": existing["status"],
            "receipt": replay,
        }}
    if action["target"] in state["dnc"]:
        receipt = _receipt(state, action, "blocked", "target is on the DNC list")
        state["actions"][action_id] = receipt
        state["events"].append({"at": _now(), "action_id": action_id, "event": "blocked_dnc"})
        return {"state": state, "result": {
            "action_id": action_id, "response_status": "blocked",
            "external_state": "not_applied", "receipt": receipt}}
    if state["quota"]["remaining"] <= 0:
        receipt = _receipt(state, action, "blocked", "quota exhausted")
        state["actions"][action_id] = receipt
        state["events"].append({"at": _now(), "action_id": action_id, "event": "blocked_quota"})
        return {"state": state, "result": {
            "action_id": action_id, "response_status": "blocked",
            "external_state": "not_applied", "receipt": receipt}}
    if action["simulate"] == "fail_before_commit":
        receipt = _receipt(state, action, "failed", "simulated failure before commit")
        state["actions"][action_id] = receipt
        state["events"].append({"at": _now(), "action_id": action_id, "event": "failed"})
        return {"state": state, "result": {
            "action_id": action_id, "response_status": "failed",
            "external_state": "not_applied", "receipt": receipt}}
    state["quota"]["remaining"] -= 1
    receipt = _receipt(state, action, "committed", "", commit=True)
    state["actions"][action_id] = receipt
    state["events"].append({"at": _now(), "action_id": action_id, "event": "committed"})
    if action["simulate"] == "timeout_after_commit":
        return {"state": state, "result": {
            "action_id": action_id, "response_status": "timeout",
            "external_state": "committed", "receipt": receipt,
            "note": "The platform committed the action; the caller only saw a timeout."}}
    return {"state": state, "result": {
        "action_id": action_id, "response_status": "ok",
        "external_state": "committed", "receipt": receipt}}


def receipt(state: Dict[str, Any], action_id: str) -> Optional[Dict[str, Any]]:
    return state.get("actions", {}).get(str(action_id))


def load(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(state: Dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


__all__ = ["SCHEMA", "ACTION_SCHEMA", "RECEIPT_SCHEMA", "SIMULATIONS",
           "reset", "validate_state", "validate_action", "act", "receipt",
           "load", "save"]
