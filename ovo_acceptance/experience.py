"""Low-touch accepted-delivery rate and Experience Failure Taxonomy."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

from . import model

SCHEMA = "ovo.experience-summary/1"
CATEGORIES = (
    "discovery_failure", "installation_failure", "invocation_failure",
    "context_failure", "data_failure", "execution_failure", "recovery_failure",
    "intelligence_failure", "delivery_failure", "intervention_failure", "value_failure",
)
ATTRIBUTIONS = (
    "requirements", "host", "professional_knowledge", "context",
    "tool", "permission", "harness", "product_design",
)
EFFORT_FIELDS = ("total_minutes", "authorization_minutes",
                 "business_input_minutes", "product_issue_minutes")


def _duration_minutes(run):
    try:
        started = datetime.fromisoformat(run["started_at"].replace("Z", "+00:00"))
        finished = datetime.fromisoformat(run["finished_at"].replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if finished.tzinfo is None:
        finished = finished.replace(tzinfo=timezone.utc)
    return (finished - started).total_seconds() / 60


def _mean(total, count):
    return round(total / count, 6) if count else None


def _summarize_bucket(runs, effort, limits, failures):
    run_ids = {run["run_id"] for run in runs}
    outcomes = {}
    taxonomy = {category: 0 for category in CATEGORIES}
    attributions = {category: 0 for category in ATTRIBUTIONS}
    accepted = 0
    missing_effort = 0
    missing_limit = 0
    high_touch_success = 0
    effort_totals = {field: 0 for field in EFFORT_FIELDS}
    durations = []
    costs = []
    major_error_counts = []
    missing_cost = 0
    missing_duration = 0
    missing_major_errors = 0
    missing_release = 0

    for failure in failures:
        if failure["run_id"] in run_ids:
            taxonomy[failure["category"]] += 1
    for run in runs:
        outcome = run["outcome"]
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
        attribution = run.get("failure_attribution")
        if attribution:
            attributions[attribution["category"]] += 1
        row = effort.get(run["run_id"])
        if row is None:
            missing_effort += 1
        else:
            for field in EFFORT_FIELDS:
                effort_totals[field] += row[field]
        limit = limits.get(run["case_id"])
        if limit is None:
            missing_limit += 1
        low_touch = (outcome == "REAL_SUCCESS" and row is not None
                     and limit is not None and row["total_minutes"] <= limit)
        if low_touch:
            accepted += 1
        elif outcome == "REAL_SUCCESS":
            high_touch_success += 1

        duration = _duration_minutes(run)
        if duration is None:
            missing_duration += 1
        else:
            durations.append(duration)
        if run.get("cost") is None:
            missing_cost += 1
        else:
            costs.append(run["cost"])
        if "major_errors" not in run:
            missing_major_errors += 1
        else:
            major_error_counts.append(len(run["major_errors"]))
        if run.get("release") is None:
            missing_release += 1

    total = len(runs)
    complete_effort = total > 0 and not missing_effort
    complete_duration = total > 0 and not missing_duration
    complete_major_errors = total > 0 and not missing_major_errors
    currencies = {cost["currency"] for cost in costs}
    complete_cost = total > 0 and not missing_cost and len(currencies) == 1
    cost_total = sum(cost["amount"] for cost in costs) if complete_cost else None
    return {
        "eligible_started": total,
        "accepted_low_touch": accepted,
        "low_touch_accepted_delivery_rate": round(accepted / total, 6) if total else None,
        "outcomes": outcomes,
        "coverage": {
            "missing_effort": missing_effort,
            "missing_human_limit": missing_limit,
            "high_touch_or_unmeasured_success": high_touch_success,
            "missing_cost": missing_cost,
            "missing_duration": missing_duration,
            "missing_major_errors": missing_major_errors,
            "missing_release": missing_release,
            "mixed_cost_currency": int(bool(costs) and len(currencies) > 1),
        },
        "human_effort_minutes": effort_totals,
        "human_effort_minutes_per_run": (
            _mean(effort_totals["total_minutes"], total) if complete_effort else None),
        "cost": {
            "total_amount": cost_total,
            "amount_per_run": _mean(cost_total, total) if complete_cost else None,
            "currency": next(iter(currencies)) if complete_cost else None,
            "observed_runs": len(costs),
        },
        "duration_minutes_per_run": _mean(sum(durations), total) if complete_duration else None,
        "major_errors": {
            "total": sum(major_error_counts) if complete_major_errors else None,
            "per_run": _mean(sum(major_error_counts), total) if complete_major_errors else None,
            "observed_runs": len(major_error_counts),
        },
        "failure_taxonomy": taxonomy,
        "failure_attribution": attributions,
    }


def _release_key(run):
    release = run.get("release")
    if release is None:
        return "unknown", None, "missing"
    artifact = release.get("artifact_sha256")
    key = "%s@%s@%s" % (release["version"], release["commit"], artifact or "artifact-unknown")
    return key, copy.deepcopy(release), "complete" if artifact else "missing_artifact"


def _difference(product, baseline, field):
    left = product.get(field)
    right = baseline.get(field)
    if left is None or right is None:
        return None
    return round(left - right, 6)


def _arm_deltas(product, baseline):
    cost_currency = None
    if product["cost"]["currency"] and product["cost"]["currency"] == baseline["cost"]["currency"]:
        cost_currency = product["cost"]["currency"]
    return {
        "low_touch_accepted_delivery_rate": _difference(
            product, baseline, "low_touch_accepted_delivery_rate"),
        "human_effort_minutes_per_run": _difference(
            product, baseline, "human_effort_minutes_per_run"),
        "cost_per_run": (_difference(
            {"value": product["cost"]["amount_per_run"]},
            {"value": baseline["cost"]["amount_per_run"]}, "value")
            if cost_currency else None),
        "cost_currency": cost_currency if product["cost"]["amount_per_run"] is not None
            and baseline["cost"]["amount_per_run"] is not None else None,
        "duration_minutes_per_run": _difference(
            product, baseline, "duration_minutes_per_run"),
        "major_errors_per_run": _difference(
            {"value": product["major_errors"]["per_run"]},
            {"value": baseline["major_errors"]["per_run"]}, "value"),
        "causality": "not_claimed",
        "boundary": "Product minus baseline is a descriptive difference, not a causal effect.",
    }


def _minutes(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError("%s must be a non-negative number" % label)
    return value


def summarize(document):
    if not isinstance(document, dict) or not isinstance(document.get("runs"), list):
        raise ValueError("experience input needs a runs array")
    runs = document["runs"]
    by_id = {}
    for run in runs:
        errors = model.validate_document(run, "agent_e2e")
        if errors:
            raise ValueError("invalid agent-e2e run %s: %s" % (
                run.get("run_id"), errors[0].get("message")))
        run_id = str(run["run_id"])
        if run_id in by_id:
            raise ValueError("duplicate run_id %s" % run_id)
        by_id[run_id] = run
    effort = document.get("effort") or {}
    limits = document.get("human_limits") or {}
    if not isinstance(effort, dict) or not isinstance(limits, dict):
        raise ValueError("effort and human_limits must be objects")
    for run_id, row in effort.items():
        if run_id not in by_id or not isinstance(row, dict):
            raise ValueError("effort references an unknown run")
        for field in EFFORT_FIELDS:
            _minutes(row.get(field), "effort.%s.%s" % (run_id, field))
        if row["total_minutes"] < sum(row[field] for field in EFFORT_FIELDS[1:]):
            raise ValueError("effort total_minutes is smaller than its components")
    for case_id, value in limits.items():
        _minutes(value, "human_limits.%s" % case_id)

    real = [run for run in runs if run.get("input_class") == "real_authorized"]
    failures = document.get("failures") or []
    if not isinstance(failures, list):
        raise ValueError("failures must be an array")
    for failure in failures:
        if not isinstance(failure, dict) or failure.get("category") not in CATEGORIES:
            raise ValueError("failure category is not registered")
        run_id = str(failure.get("run_id") or "")
        if run_id not in by_id:
            raise ValueError("failure references an unknown run")

    overall = _summarize_bucket(real, effort, limits, failures)
    per_case = {
        case_id: _summarize_bucket(
            [run for run in real if run["case_id"] == case_id], effort, limits, failures)
        for case_id in sorted({run["case_id"] for run in real})
    }
    by_arm = {
        arm: _summarize_bucket(
            [run for run in real if run["arm"] == arm], effort, limits, failures)
        for arm in ("product", "baseline")
    }
    by_arm_release = {}
    for run in real:
        arm = run["arm"]
        key, release, identity_status = _release_key(run)
        rows = by_arm_release.setdefault(arm, {})
        if key not in rows:
            rows[key] = {
                "release": release,
                "release_identity_status": identity_status,
                "runs": [],
            }
        rows[key]["runs"].append(run)
    for rows in by_arm_release.values():
        for key, row in list(rows.items()):
            runs_for_release = row.pop("runs")
            row.update(_summarize_bucket(runs_for_release, effort, limits, failures))

    result = {
        "schema": SCHEMA,
        "scope": "real_authorized_started_runs",
        "formula": "accepted low-touch real-authorized runs / all started real-authorized runs",
        "cases": per_case,
        "non_real_observations": len(runs) - len(real),
        "by_arm": by_arm,
        "by_arm_release": by_arm_release,
        "arm_deltas": {"product_minus_baseline": _arm_deltas(
            by_arm["product"], by_arm["baseline"])},
        "boundary": "Human-effort records are separate observations. Synthetic runs, missing effort and missing limits never become zero-touch successes; the rate is descriptive, not causal.",
    }
    result.update(overall)
    return result
