"""Compile the rules that actually apply to one content request.

This is deliberately a pure function: no model calls, no filesystem writes and
no product state. It follows the same shape as Growovo's effective policy:
ordered decisions, an explainable record and a SHA-256 over the inputs.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import platforms, voice
from .contracts import EFFECTIVE_CONTENT_POLICY_SCHEMA

HARD_KINDS = ("hard",)
CONSTRAINT_KINDS = ("hard", "official")


class PolicyError(ValueError):
    pass


def _canonical(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(payload: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def _source(rule: Dict[str, Any]) -> str:
    refs = rule.get("source_refs") or []
    return refs[0] if refs else "pack:%s" % rule["rule_id"]


def _applied(rule: Dict[str, Any]) -> Dict[str, Any]:
    return {"rule_id": rule["rule_id"], "kind": rule["kind"],
            "source": _source(rule), "value": rule.get("value") or {}}


def _topic(rule_id: str) -> str:
    parts = rule_id.split(".")
    return ".".join(parts[2:]) if len(parts) > 2 else rule_id


def _business_entries(business: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries = []
    for key in ("cta_required", "product_mention", "disclosure_required"):
        if key in business:
            entries.append({"rule_id": "business.%s" % key, "kind": "business_task",
                            "source": "business", "value": {"value": business[key]}})
    return entries


def _voice_entries(profile: Optional[Dict[str, Any]], register_name: str) -> List[Dict[str, Any]]:
    if not profile:
        return []
    merged: Dict[str, Any] = {}
    merged.update(voice.preferences(profile))
    merged.update(voice.register(profile, register_name))
    return [{"rule_id": "voice.%s" % key, "kind": "voice", "source": "voice_profile",
             "value": {"value": value}} for key, value in sorted(merged.items())]


def _request_overrides(request: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    raw = request.get("overrides") or {}
    out: Dict[str, Dict[str, Any]] = {}
    if not isinstance(raw, dict):
        return out
    for key, value in raw.items():
        if isinstance(value, dict):
            out[str(key)] = {"reason": str(value.get("reason") or "user_request"),
                             "value": value.get("value")}
        else:
            out[str(key)] = {"reason": "user_request", "value": value}
    return out


def _hard_conflicts(rules: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for rule in rules:
        if rule["kind"] in CONSTRAINT_KINDS:
            groups.setdefault((rule["platform"], _topic(rule["rule_id"])), []).append(rule)
    conflicts = []
    for (platform, topic), group in sorted(groups.items()):
        values = {_canonical(rule["value"]) for rule in group}
        if len(values) > 1 and all(rule.get("official_limit") for rule in group):
            conflicts.append({"rule_id": group[0]["rule_id"],
                              "conflict": "%s/%s has %d incompatible official values"
                                          % (platform, topic, len(values)),
                              "needs": "owner_decision"})
    return conflicts


def compile_policy(request: Dict[str, Any], pack: Dict[str, Any], *,
                   profile: Optional[Dict[str, Any]] = None,
                   business: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not isinstance(request, dict):
        raise PolicyError("request must be an object")
    platform = str(request.get("platform") or "")
    artifact_type = str(request.get("artifact_type") or "any")
    intent = str(request.get("intent") or "")
    if not platform:
        raise PolicyError("request.platform is required")

    selected = platforms.select(pack, platform=platform, artifact_type=artifact_type,
                                intent=intent or None, scope="content")
    overrides = _request_overrides(request)
    applied: List[Dict[str, Any]] = []
    overridden: List[Dict[str, Any]] = []
    dropped: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []

    for rule in selected:
        rule_id = rule["rule_id"]
        override = overrides.get(rule_id) or overrides.get(_topic(rule_id))
        kind = rule["kind"]
        if kind == "hard":
            if override is not None:
                unresolved.append({"rule_id": rule_id,
                                   "conflict": "user request cannot override a hard rule",
                                   "needs": "owner_decision"})
            else:
                applied.append(_applied(rule))
        elif kind == "official":
            if override is not None:
                if rule["overridable"]:
                    overridden.append({"rule_id": rule_id, "by": "user_request",
                                       "reason": override["reason"]})
                else:
                    unresolved.append({"rule_id": rule_id,
                                       "conflict": "official rule is not overridable",
                                       "needs": "owner_decision"})
            else:
                applied.append(_applied(rule))
        elif kind == "editorial_default":
            if override is not None:
                overridden.append({"rule_id": rule_id, "by": "user_request",
                                   "reason": override["reason"]})
            else:
                applied.append(_applied(rule))
        elif kind == "growth_heuristic":
            if request.get("allow_growth_heuristics") is True:
                applied.append(_applied(rule))
            else:
                dropped.append({"rule_id": rule_id, "reason": "growth_heuristics_not_requested"})
        elif kind == "experimental":
            if request.get("allow_experimental") is True:
                applied.append(_applied(rule))
            else:
                dropped.append({"rule_id": rule_id, "reason": "experimental_not_requested"})
        else:
            if request.get("include_historical") is True:
                applied.append(_applied(rule))
            else:
                dropped.append({"rule_id": rule_id, "reason": "historical_not_requested"})

    business = business or {}
    business_entries = _business_entries(business)
    requirements = request.get("requirements") or {}
    marketing = requirements.get("marketing")
    cta = requirements.get("cta")
    for entry in business_entries:
        if entry["rule_id"] == "business.cta_required" and (marketing is False or cta in (None, "", "none")):
            overridden.append({"rule_id": entry["rule_id"], "by": "user_request",
                               "reason": "request says this is not a marketing piece"})
            continue
        applied.append(entry)

    applied.extend(_voice_entries(profile, str(request.get("register") or request.get("intent") or "default")))
    unresolved.extend(_hard_conflicts(selected))

    applied = sorted(applied, key=lambda item: item["rule_id"])
    overridden = sorted(overridden, key=lambda item: item["rule_id"])
    dropped = sorted(dropped, key=lambda item: item["rule_id"])
    unresolved = sorted(unresolved, key=lambda item: item["rule_id"])

    request_digest = _digest(request)
    body = {"request_digest": request_digest, "applied": applied,
            "overridden": overridden, "dropped": dropped, "unresolved": unresolved}
    record = {"schema": EFFECTIVE_CONTENT_POLICY_SCHEMA, **body, "digest": _digest(body)}
    errors = []
    from . import schema as schema_mod
    errors = schema_mod.validate(record, EFFECTIVE_CONTENT_POLICY_SCHEMA)
    if errors:
        raise PolicyError("compiled policy is invalid: %s" % errors)
    return record
