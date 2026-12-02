"""Capability and policy health: coverage, invocation and conflict signals."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from . import registry

SCHEMA = "ovo.eval-policy-health/1"
CONFLICT_SCHEMA = "ovo.eval-policy-conflicts/1"


def _usage_rows(paths: Iterable[Any]) -> List[Dict[str, Any]]:
    rows = []
    for item in paths:
        path = Path(item)
        candidates = sorted(path.glob("*.jsonl")) if path.is_dir() else [path]
        for candidate in candidates:
            if not candidate.is_file():
                continue
            for line in candidate.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    return rows


def analyze(root: Path, usage_paths: Iterable[Any]) -> Dict[str, Any]:
    data = registry.load_catalog(Path(root))
    cases = [registry.load(path / "case.json") for path in registry.list_cases(Path(root))]
    cases_by_scenario: Dict[str, int] = {}
    for case in cases:
        scenario_id = str(case.get("scenario_id"))
        cases_by_scenario[scenario_id] = cases_by_scenario.get(scenario_id, 0) + 1
    rows = _usage_rows(usage_paths)
    by_capability: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        capability = str(row.get("capability") or "unknown")
        entry = by_capability.setdefault(capability, {
            "total": 0, "status": {}, "fallbacks": 0,
        })
        entry["total"] += 1
        status = str(row.get("status") or "unknown")
        entry["status"][status] = entry["status"].get(status, 0) + 1
        if row.get("fallback"):
            entry["fallbacks"] += 1
    capabilities = []
    dead = []
    for capability in data["capabilities"].values():
        capability_id = capability["capability_id"]
        usage = by_capability.get(capability_id, {"total": 0, "status": {}, "fallbacks": 0})
        scenario_count = len(capability.get("scenario_ids") or [])
        case_count = sum(cases_by_scenario.get(scenario_id, 0)
                         for scenario_id in capability.get("scenario_ids") or [])
        success = int(usage["status"].get("ok") or 0)
        capabilities.append({
            "capability_id": capability_id,
            "product": capability.get("product"),
            "scenarios": scenario_count,
            "cases": case_count,
            "usage_total": usage["total"],
            "successes": success,
            "success_rate": round(success / usage["total"], 4)
            if usage["total"] else None,
            "status": usage["status"],
            "fallbacks": usage["fallbacks"],
        })
        if scenario_count and usage["total"] == 0:
            dead.append(capability_id)
    return {
        "schema": SCHEMA,
        "capabilities": capabilities,
        "usage_rows": len(rows),
        "not_measured": len(rows) == 0,
        "dead_policy_candidates": [] if len(rows) == 0 else sorted(dead),
        "unmeasured_capabilities": sorted(dead) if len(rows) == 0 else [],
        "boundary": "Zero invocations is not a deletion decision: a rare safety rule "
                    "can be valuable. Use applicability, severity and ablation together.",
    }


def detect_conflicts(rules_doc: Dict[str, Any]) -> Dict[str, Any]:
    rules = rules_doc.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules must be a non-empty array")
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError("rules[%d] must be an object" % index)
        for key in ("rule_id", "scope", "action"):
            if not isinstance(rule.get(key), str) or not rule[key].strip():
                raise ValueError("rules[%d].%s must be non-empty" % (index, key))
        condition = json.dumps(rule.get("condition") or {}, sort_keys=True,
                               ensure_ascii=False)
        key = "%s|%s" % (rule["scope"], condition)
        groups.setdefault(key, []).append(rule)
    conflicts = []
    for key, group in groups.items():
        actions = sorted({rule["action"] for rule in group})
        if len(actions) > 1:
            conflicts.append({
                "scope_condition": key,
                "rule_ids": [rule["rule_id"] for rule in group],
                "actions": actions,
            })
    return {
        "schema": CONFLICT_SCHEMA,
        "rules": len(rules),
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
        "boundary": "A structural conflict signal; product policy precedence still "
                    "decides which rule is authoritative.",
    }


__all__ = ["SCHEMA", "CONFLICT_SCHEMA", "analyze", "detect_conflicts"]
