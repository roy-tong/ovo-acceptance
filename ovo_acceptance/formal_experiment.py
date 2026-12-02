"""Opt-in strict validation for paired, pre-registered Agent E2E experiments."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from . import model

SCHEMA = "ovo.formal-experiment-validation/1"


def _error(code, path, message):
    return {"code": code, "path": path, "message": message}


def _instant(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def _prefixed(errors, prefix):
    return [dict(item, path=prefix + ("." if item.get("path") else "") + item.get("path", ""))
            for item in errors]


def _manifest_entry(manifests, singular, plural, case_id):
    if not isinstance(manifests, dict):
        return None
    entries = manifests.get(plural)
    if isinstance(entries, dict) and case_id in entries:
        return entries[case_id]
    return manifests.get(singular)


def _actual_digest(entry, path, mismatch_code, errors):
    if entry is None:
        return None
    if not isinstance(entry, dict):
        errors.append(_error(
            "MANIFEST_PATH_INVALID", path, "manifest entry must be an object with a path string"))
        return None
    source_path = entry.get("path")
    if not isinstance(source_path, str) or not source_path.strip():
        errors.append(_error(
            "MANIFEST_PATH_INVALID", path + ".path", "path must be a non-empty string"))
        return None
    try:
        actual = "sha256:" + hashlib.sha256(Path(source_path).read_bytes()).hexdigest()
    except (OSError, ValueError) as exc:
        errors.append(_error("MANIFEST_UNREADABLE", path + ".path", str(exc)))
        return None
    declared = entry.get("sha256")
    if declared is not None and declared != actual:
        errors.append(_error(
            mismatch_code, path + ".sha256",
            "declared manifest digest does not match the supplied bytes"))
    return actual


def _check_manifest(runs, entry, field, singular, mismatch_code, errors):
    path = "manifests." + singular
    error_count = len(errors)
    actual = _actual_digest(entry, path, mismatch_code, errors)
    if actual is None:
        if len(errors) == error_count:
            errors.append(_error(
                mismatch_code, path, "a readable manifest with actual bytes is required"))
        return
    for index, run in enumerate(runs):
        if run.get(field) != actual:
            errors.append(_error(
                mismatch_code, "runs[%d].%s" % (index, field),
                "run declaration does not match the recomputed manifest digest"))


def _check_pair(case_id, pair, errors):
    arms = [run.get("arm") for run in pair]
    if len(pair) != 2 or set(arms) != {"product", "baseline"}:
        errors.append(_error(
            "INCOMPLETE_PAIR", "case[%s]" % case_id,
            "a formal case needs exactly one product run and one baseline run"))
        return
    first, second = pair
    if (first["agent"].get("host"), first["agent"].get("model")) != (
            second["agent"].get("host"), second["agent"].get("model")):
        errors.append(_error(
            "HOST_MODEL_MISMATCH", "case[%s]" % case_id,
            "paired arms must use the same host and model"))
    if first.get("product") != second.get("product"):
        errors.append(_error(
            "PAIR_PRODUCT_MISMATCH", "case[%s].product" % case_id,
            "paired arms must use the same product"))
    for field, code in (("paired_input_manifest_sha256", "PAIRED_INPUT_MISMATCH"),
                        ("authorization_manifest_sha256", "AUTHORIZATION_MISMATCH")):
        if first.get(field) is not None and second.get(field) is not None \
                and first.get(field) != second.get(field):
            errors.append(_error(
                code, "case[%s].%s" % (case_id, field),
                "paired arms must reference the same manifest bytes"))


def _check_second_tasks(runs, by_id, errors):
    for index, run in enumerate(runs):
        if run.get("reuse_or_adoption_claim") is not True:
            continue
        ref = run.get("second_task_ref")
        target = by_id.get(ref)
        path = "runs[%d].second_task_ref" % index
        if target is None:
            if ref:
                errors.append(_error(
                    "SECOND_TASK_UNKNOWN", path, "second task run is not present in runs"))
            continue
        if target.get("case_id") == run.get("case_id"):
            errors.append(_error(
                "SECOND_TASK_SAME_CASE", path, "reuse needs a different task case"))
        started = _instant(target.get("started_at"))
        finished = _instant(run.get("finished_at"))
        if started is None or finished is None or started <= finished:
            errors.append(_error(
                "SECOND_TASK_CHRONOLOGY", path,
                "the second task must start after the first task finishes"))
        if target.get("arm") != run.get("arm") \
                or target.get("agent", {}).get("host") != run.get("agent", {}).get("host") \
                or target.get("agent", {}).get("model") != run.get("agent", {}).get("model"):
            errors.append(_error(
                "SECOND_TASK_COMPARABILITY", path,
                "the second task must preserve arm, host and model"))
        evidence = target.get("evidence") or {}
        review = target.get("human_review") or {}
        if target.get("outcome") != "REAL_SUCCESS" or review.get("accepted") is not True \
                or not evidence.get("deliverable_refs") \
                or not str(evidence.get("human_review_ref") or "").strip():
            errors.append(_error(
                "SECOND_TASK_EVIDENCE", path,
                "reuse or adoption needs a second accepted delivery with evidence"))


def validate(experiment, runs, manifests=None):
    """Validate one formal experiment without executing runs or external actions."""
    errors = []
    experiment_structurally_valid = isinstance(experiment, dict)
    if not experiment_structurally_valid:
        experiment = {}
        errors.append(_error("TYPE", "experiment", "experiment must be an object"))
    else:
        schema_errors = model.validate_instance(experiment, model.load_schema("experiment"))
        if schema_errors:
            errors.extend(_prefixed(schema_errors, "experiment"))
            experiment_structurally_valid = False
        else:
            errors.extend(_prefixed(model.validate_document(experiment, "experiment"), "experiment"))
    if not isinstance(runs, list):
        runs = []
        errors.append(_error("TYPE", "runs", "runs must be an array"))
    if not runs:
        errors.append(_error(
            "RUNS_REQUIRED", "runs", "a formal experiment needs at least one complete run pair"))
    manifests = manifests if isinstance(manifests, dict) else {}

    experiment_id = experiment.get("experiment_id")
    origin_product = experiment.get("origin_product")
    if origin_product == "family":
        errors.append(_error(
            "FAMILY_PRODUCT_SET_REQUIRED", "experiment.origin_product",
            "family experiments require an explicit registered product set; "
            "the formal run schema does not support one, so validation fails closed"))
    design_hash = experiment.get("design_sha256")
    registered_at = None
    window_start = None
    window_end = None
    registered_arms = {}
    if experiment_structurally_valid:
        registered_at = _instant(experiment.get("registered_at"))
        window = experiment["window"]
        window_start = _instant(window.get("start"))
        window_end = _instant(window.get("end"))
        design = experiment["design"]
        registered_arms = {item["arm_id"]: item for item in design["arms"]}
    if registered_at is None:
        errors.append(_error(
            "REGISTRATION_TIMESTAMP_REQUIRED", "experiment.registered_at",
            "a formal experiment needs a valid registration timestamp"))
    if not experiment.get("authorization_refs"):
        errors.append(_error(
            "AUTHORIZATION_REF_REQUIRED", "experiment.authorization_refs",
            "the formal profile needs an authorization manifest reference"))

    by_id = {}
    pairs = {}
    valid_runs = []
    invalid_run_indexes = set()
    for index, run in enumerate(runs):
        path = "runs[%d]" % index
        if not isinstance(run, dict):
            errors.append(_error("TYPE", path, "run must be an object"))
            invalid_run_indexes.add(index)
            continue
        schema_errors = model.validate_instance(run, model.load_schema("agent_e2e"))
        if schema_errors:
            errors.extend(_prefixed(schema_errors, path))
            invalid_run_indexes.add(index)
            continue
        errors.extend(_prefixed(model.validate_document(run, "agent_e2e"), path))
        valid_runs.append(run)
        run_id = run.get("run_id")
        if run_id in by_id:
            errors.append(_error("DUPLICATE_ID", path + ".run_id", "duplicate run id"))
        else:
            by_id[run_id] = run
        if run.get("experiment_id") != experiment_id:
            errors.append(_error(
                "EXPERIMENT_BINDING_MISMATCH", path + ".experiment_id",
                "run must reference the formal experiment"))
        if origin_product != "family" and run.get("product") != origin_product:
            errors.append(_error(
                "ORIGIN_PRODUCT_MISMATCH", path + ".product",
                "run product must match the non-family experiment origin_product"))
        arm_id = run.get("experiment_arm_id")
        registered_arm = registered_arms.get(arm_id)
        role = registered_arm.get("role") if registered_arm else None
        expected_role = {"product": "treatment", "baseline": "control"}.get(run.get("arm"))
        if role is None or role != expected_role:
            errors.append(_error(
                "ARM_BINDING_MISMATCH", path + ".experiment_arm_id",
                "run arm must match its registered treatment/control role"))
        if run.get("experiment_design_sha256") != design_hash:
            errors.append(_error(
                "DESIGN_BINDING_MISMATCH", path + ".experiment_design_sha256",
                "run must bind the registered design fingerprint"))
        if run.get("preregistered") is not True \
                or not str(run.get("preregistration_ref") or "").strip():
            errors.append(_error(
                "PREREGISTRATION_REQUIRED", path + ".preregistered",
                "formal runs need a preregistration reference"))
        if run.get("input_class") != "real_authorized":
            errors.append(_error(
                "FORMAL_REAL_INPUT_REQUIRED", path + ".input_class",
                "the strict Agent E2E profile requires authorized real input"))
        if run.get("task_class") not in ("unseen_task", "real_business_delegation"):
            errors.append(_error(
                "FORMAL_TASK_CLASS_REQUIRED", path + ".task_class",
                "formal comparisons use unseen tasks or real business delegations"))
        started = _instant(run.get("started_at"))
        finished = _instant(run.get("finished_at"))
        if started is None or finished is None:
            errors.append(_error(
                "RUN_TIMESTAMP_REQUIRED", path, "valid start and finish timestamps are required"))
        else:
            if registered_at is not None and started < registered_at:
                errors.append(_error(
                    "RUN_BEFORE_REGISTRATION", path + ".started_at",
                    "formal runs cannot start before experiment registration"))
            if window_start is not None and started < window_start \
                    or window_end is not None and finished > window_end:
                errors.append(_error(
                    "RUN_OUTSIDE_WINDOW", path,
                    "formal runs must stay inside the registered window"))
        for field, code in (("paired_input_manifest_sha256", "PAIRED_INPUT_MANIFEST_REQUIRED"),
                            ("authorization_manifest_sha256", "AUTHORIZATION_MANIFEST_REQUIRED")):
            if not run.get(field):
                errors.append(_error(
                    code, path + "." + field, "the strict profile requires this manifest digest"))
        release = run.get("release") or {}
        if run.get("arm") == "product":
            if not release.get("version") or not release.get("commit"):
                errors.append(_error(
                    "RELEASE_IDENTITY_REQUIRED", path + ".release",
                    "the product arm needs release version and commit"))
            if not release.get("artifact_sha256"):
                errors.append(_error(
                    "ARTIFACT_DIGEST_REQUIRED", path + ".release.artifact_sha256",
                    "the product arm needs an actual artifact digest"))
        pairs.setdefault(run.get("case_id"), []).append(run)

    if experiment.get("state") == "completed":
        for arm_id, arm in registered_arms.items():
            observed = sum(run.get("experiment_arm_id") == arm_id for run in valid_runs)
            planned = arm["planned_sample_size"]
            if observed == 0:
                errors.append(_error(
                    "REGISTERED_ARM_MISSING", "experiment.design.arms",
                    "completed experiment has no observed runs for registered arm %s" % arm_id))
            if observed < planned:
                errors.append(_error(
                    "PLANNED_SAMPLE_SIZE_MISMATCH", "experiment.design.arms",
                    "completed arm %s has %d observed runs; planned_sample_size is %d. "
                    "over-sampling is allowed only as additional complete valid pairs."
                    % (arm_id, observed, planned)))

    for case_id, pair in pairs.items():
        _check_pair(str(case_id), pair, errors)
        entry = _manifest_entry(manifests, "paired_input", "paired_inputs", case_id)
        _check_manifest(pair, entry, "paired_input_manifest_sha256", "paired_input",
                        "PAIRED_INPUT_MANIFEST_MISMATCH", errors)
        entry = _manifest_entry(manifests, "authorization", "authorizations", case_id)
        _check_manifest(pair, entry, "authorization_manifest_sha256", "authorization",
                        "AUTHORIZATION_MANIFEST_MISMATCH", errors)

    artifacts = manifests.get("artifacts") if isinstance(manifests, dict) else {}
    for index, run in enumerate(runs):
        if index in invalid_run_indexes:
            continue
        run_id = run.get("run_id")
        entry = artifacts.get(run_id) if isinstance(artifacts, dict) else None
        declared = (run.get("release") or {}).get("artifact_sha256")
        if run.get("arm") == "baseline" and not declared and entry is None:
            continue
        if entry is None:
            errors.append(_error(
                "ARTIFACT_MANIFEST_REQUIRED", "manifests.artifacts.%s" % run_id,
                "supply the artifact bytes for this run"))
            continue
        actual = _actual_digest(
            entry, "manifests.artifacts.%s" % run_id, "ARTIFACT_DIGEST_MISMATCH", errors)
        if actual is not None and declared != actual:
            errors.append(_error(
                "ARTIFACT_DIGEST_MISMATCH", "runs[%d].release.artifact_sha256" % index,
                "release digest does not match the recomputed artifact bytes"))

    _check_second_tasks(valid_runs, by_id, errors)
    return {
        "schema": SCHEMA,
        "experiment_id": experiment_id,
        "status": "VALID" if not errors else "INVALID",
        "ok": not errors,
        "run_count": len(runs),
        "paired_cases": len(pairs),
        "errors": errors,
        "boundary": "Strict document and byte validation only. Descriptive arm differences are not causal claims; this command does not execute runs or external actions.",
    }


__all__ = ["SCHEMA", "validate"]
