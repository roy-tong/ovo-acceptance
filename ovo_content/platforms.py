"""Platform knowledge pack: load, validate, select and compare platform rules.

The pack is data, not a runtime. A product may vendor a pinned snapshot and
stay installable without this package; when the package is present it can
validate that snapshot and resolve which rules apply to one request.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import schema
from .contracts import PLATFORM_PACK_SCHEMA, PLATFORM_RULE_SCHEMA

KINDS = ("hard", "official", "editorial_default", "growth_heuristic", "experimental", "historical")
CONTENT_KINDS = ("hard", "official", "editorial_default")
EVIDENCE_STATUSES = ("official", "verified", "pending_revalidation", "unverified")


class PackError(ValueError):
    pass


def knowledge_dir() -> Path:
    source = Path(__file__).resolve().parent.parent / "knowledge"
    if source.is_dir():
        return source
    return Path(__file__).resolve().parent / "knowledge"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _rule_paths(base: Path, entry: Dict[str, Any]) -> Tuple[Path, Path]:
    return base / "platforms" / entry["rules"], base / "platforms" / entry["sources"]


def load_pack(root: Optional[str] = None) -> Dict[str, Any]:
    base = Path(root) if root else knowledge_dir()
    registry = _load_json(base / "platforms" / "registry.json")
    registry_errors = schema.validate(registry, PLATFORM_PACK_SCHEMA)
    if registry_errors:
        raise PackError("invalid platform pack registry: %s" % registry_errors)
    platforms: Dict[str, Dict[str, Any]] = {}
    for entry in registry["platforms"]:
        if entry["status"] != "active":
            continue
        rules_path, sources_path = _rule_paths(base, entry)
        rules = _load_json(rules_path)
        sources = _load_json(sources_path)
        if not isinstance(rules, list):
            raise PackError("%s must contain a list of rules" % rules_path)
        for rule in rules:
            errors = schema.validate(rule, PLATFORM_RULE_SCHEMA)
            if errors:
                raise PackError("%s: %s" % (rules_path, errors))
            if rule["platform"] != entry["platform"]:
                raise PackError("%s declares platform %r, registry says %r"
                                % (rules_path, rule["platform"], entry["platform"]))
        platforms[entry["platform"]] = {"entry": entry, "rules": rules, "sources": sources}
    return {"registry": registry, "platforms": platforms, "root": str(base)}


def iter_rules(pack: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    for entry in pack["platforms"].values():
        for rule in entry["rules"]:
            yield rule


def pack_digest(pack: Dict[str, Any]) -> str:
    payload = {
        "registry": pack["registry"],
        "platforms": {platform: {"rules": entry["rules"], "sources": entry["sources"]}
                      for platform, entry in sorted(pack["platforms"].items())},
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _as_date(value: str) -> date:
    return date.fromisoformat(value)


def validate_pack(pack: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    registry = pack["registry"]
    reviewed = _as_date(registry["reviewed_at"])
    if _as_date(registry["review_after"]) <= reviewed:
        errors.append("registry.review_after must be later than reviewed_at")
    seen: Dict[str, str] = {}
    for platform, entry in pack["platforms"].items():
        for rule in entry["rules"]:
            rule_id = rule["rule_id"]
            if rule_id in seen:
                errors.append("duplicate rule_id %r in %s and %s" % (rule_id, seen[rule_id], platform))
            seen[rule_id] = platform
            if rule["scope"] == "content" and rule["kind"] not in KINDS:
                errors.append("%s has unknown kind %r" % (rule_id, rule["kind"]))
            if rule["kind"] != "experimental" and not rule["source_refs"]:
                errors.append("%s has no source_refs; only experimental rules may omit provenance" % rule_id)
            if rule["kind"] == "hard" and rule["overridable"]:
                errors.append("%s is hard but marked overridable" % rule_id)
            if rule["official_limit"] and rule["kind"] not in ("hard", "official"):
                errors.append("%s claims official_limit but kind is %r" % (rule_id, rule["kind"]))
            try:
                if _as_date(rule["review_after"]) <= reviewed:
                    errors.append("%s.review_after is not later than the pack review date" % rule_id)
            except ValueError:
                errors.append("%s.review_after is not YYYY-MM-DD" % rule_id)
            if rule["evidence_status"] not in EVIDENCE_STATUSES:
                errors.append("%s has unknown evidence_status %r" % (rule_id, rule["evidence_status"]))
    for platform, entry in pack["platforms"].items():
        entry_review = entry["entry"].get("review_after")
        if entry_review and _as_date(entry_review) <= reviewed:
            errors.append("platform %s review_after is not later than reviewed_at" % platform)
    return errors


def select(pack: Dict[str, Any], *, platform: Optional[str] = None,
           artifact_type: Optional[str] = None, intent: Optional[str] = None,
           scope: str = "content",
           kinds: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    allowed = set(kinds) if kinds is not None else None
    selected: List[Dict[str, Any]] = []
    for rule in iter_rules(pack):
        if platform and rule["platform"] != platform:
            continue
        if artifact_type and rule["artifact_type"] not in ("any", artifact_type):
            continue
        if scope and rule["scope"] != scope:
            continue
        # 带意图的规则只在任务意图明确且匹配时生效；缺意图时不能把
        # 产品推广与编辑洞察两套长度同时选进来。
        if rule.get("intent") and (not intent or intent not in rule["intent"]):
            continue
        if allowed is not None and rule["kind"] not in allowed:
            continue
        selected.append(rule)
    return sorted(selected, key=lambda item: (item["kind"], item["rule_id"]))


def _topic(rule_id: str) -> str:
    parts = rule_id.split(".")
    return ".".join(parts[2:]) if len(parts) > 2 else rule_id


def diff(pack: Dict[str, Any]) -> Dict[str, Any]:
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for rule in iter_rules(pack):
        groups.setdefault((rule["platform"], _topic(rule["rule_id"])), []).append(rule)
    rows: List[Dict[str, Any]] = []
    counts = {"same": 0, "scope_diff": 0, "conflict": 0, "single_source": 0,
              "missing_source": 0, "unverified": 0}
    for (platform, topic), rules in sorted(groups.items()):
        values = {json.dumps(rule["value"], sort_keys=True, ensure_ascii=False) for rule in rules}
        origins = sorted({rule.get("origin") or "family" for rule in rules})
        if len(rules) == 1:
            status = "single_source"
        elif len(values) == 1:
            status = "same"
        elif all(rule["kind"] in ("hard", "official") and rule["official_limit"] for rule in rules):
            status = "conflict"
        else:
            status = "scope_diff"
        if any(not rule["source_refs"] for rule in rules):
            status = "missing_source" if status in ("same", "single_source") else status
        if any(rule["evidence_status"] == "unverified" for rule in rules):
            counts["unverified"] += 1
        counts[status] += 1
        rows.append({"platform": platform, "topic": topic, "status": status,
                     "origins": origins,
                     "values": [rule["value"] for rule in rules],
                     "rule_ids": [rule["rule_id"] for rule in rules]})
    return {"counts": counts, "rows": rows}


def stats(pack: Dict[str, Any]) -> Dict[str, Any]:
    rules = list(iter_rules(pack))
    by_kind: Dict[str, int] = {}
    by_origin: Dict[str, int] = {}
    for rule in rules:
        by_kind[rule["kind"]] = by_kind.get(rule["kind"], 0) + 1
        origin = rule.get("origin") or "family"
        by_origin[origin] = by_origin.get(origin, 0) + 1
    return {"platforms": len(pack["platforms"]), "rules": len(rules),
            "by_kind": by_kind, "by_origin": by_origin,
            "digest": pack_digest(pack)}
