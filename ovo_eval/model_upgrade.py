"""Convert evaluation runs into the shared four-arm model-upgrade test."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from ovo_acceptance import model_upgrade as acceptance_upgrade

METRICS = {
    "quality_score": {"metric_id": "quality_score", "definition": "Rubric quality score",
                      "unit": "points", "direction": "higher_better"},
    "human_minutes": {"metric_id": "human_minutes", "definition": "Human minutes per run",
                      "unit": "minutes", "direction": "lower_better"},
    "total_cost": {"metric_id": "total_cost", "definition": "Measured run cost",
                   "unit": "currency", "direction": "lower_better"},
    "service": {"metric_id": "service_success", "definition": "Service verdict PASS",
                "unit": "boolean", "direction": "higher_better"},
}


def _value(run: Dict[str, Any], metric: str) -> Optional[float]:
    if metric == "service":
        return 1.0 if run.get("verdict") == "PASS" else 0.0
    value = (run.get("metrics") or {}).get(metric)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def build_test(runs: Iterable[Dict[str, Any]], *, task_id: str,
               weak_model: str, strong_model: str,
               metric: str = "quality_score") -> Dict[str, Any]:
    if metric not in METRICS:
        raise ValueError("unknown metric %r (use %s)" % (metric, ", ".join(sorted(METRICS))))
    if weak_model == strong_model:
        raise ValueError("weak_model and strong_model must differ")
    cases: Dict[str, Dict[Tuple[str, str], Dict[int, Dict[str, Any]]]] = {}
    for run in runs:
        model = str((run.get("host") or {}).get("model") or "")
        arm = str(run.get("arm") or "")
        if model not in (weak_model, strong_model) or arm not in ("host_only", "host_plus_ovo"):
            continue
        case_id = str(run.get("case_id"))
        repetition = int(run.get("repetition_index") or 0)
        cases.setdefault(case_id, {}).setdefault((arm, model), {})[repetition] = run
    selected = None
    for case_id, arms in sorted(cases.items()):
        needed = [("host_only", weak_model), ("host_plus_ovo", weak_model),
                  ("host_only", strong_model), ("host_plus_ovo", strong_model)]
        if not all(key in arms for key in needed):
            continue
        common = set(arms[needed[0]])
        for key in needed[1:]:
            common &= set(arms[key])
        if not common:
            continue
        repetition = min(common)
        selected = (case_id, {key: arms[key][repetition] for key in needed})
        break
    if selected is None:
        raise ValueError("no case has all four arms for %s and %s"
                         % (weak_model, strong_model))
    case_id, chosen = selected
    arm_names = {
        ("host_only", weak_model): "weak_without_product",
        ("host_plus_ovo", weak_model): "weak_with_product",
        ("host_only", strong_model): "strong_without_product",
        ("host_plus_ovo", strong_model): "strong_with_product",
    }
    arms = {}
    product = chosen[("host_plus_ovo", weak_model)].get("product") or {}
    for key, name in arm_names.items():
        run = chosen[key]
        value = _value(run, metric)
        if value is None:
            raise ValueError("run %s has no %s" % (run.get("run_id"), metric))
        evidence = run.get("evidence_refs") or []
        if not evidence:
            raise ValueError("run %s has no evidence ref" % run.get("run_id"))
        arms[name] = {
            "run_ref": run.get("run_id"),
            "evidence_ref": evidence[0],
            "value": value,
            "accepted": run.get("user_acceptance") in ("ACCEPTED", "ACCEPTED_WITH_GAP"),
            "fresh_session": (run.get("environment") or {}).get("fresh_session") is True,
            "natural_language_task": True,
            "solution_hints_provided": False,
        }
    return {
        "schema": "ovo.model-upgrade-test/1",
        "test_id": "MUT-%s" % case_id,
        "task_id": task_id,
        "input_class": (chosen[("host_plus_ovo", weak_model)].get("environment") or {}).get(
            "input_class", "synthetic"),
        "product": {"name": product.get("name"), "version": product.get("version")},
        "weak_model": weak_model,
        "strong_model": strong_model,
        "metric": METRICS[metric],
        "comparability": {
            "same_task": True,
            "same_inputs": True,
            "same_authorization": True,
            "same_acceptance_rubric": True,
            "same_budget": True,
        },
        "arms": arms,
    }


def compare(runs: Iterable[Dict[str, Any]], **kwargs) -> Dict[str, Any]:
    return acceptance_upgrade.compare(build_test(runs, **kwargs))


__all__ = ["METRICS", "build_test", "compare"]
