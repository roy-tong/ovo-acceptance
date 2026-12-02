from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from ovo_acceptance import model


def gates(status: str = "INDETERMINATE") -> Dict[str, Dict[str, Any]]:
    return {
        gate: {"status": status, "evidence_refs": ["e1"], "note": "test gate"}
        for gate in model.HARD_GATES
    }


def scenario_doc(**overrides) -> Dict[str, Any]:
    doc = {
        "schema": "ovo.eval-scenario/1",
        "scenario_id": "A-S01",
        "revision": 1,
        "product": "askovo",
        "service": "demand_validation",
        "capability_ids": ["ASK-C01"],
        "business_goal": "判断需求是否值得投入",
        "delegation_modes": ["delegated"],
        "applicable_hosts": ["codex"],
        "case_refs": ["A-S01-CASE-001"],
        "evaluation": {
            "target_maturity": "C2",
            "hard_gates": ["H1", "H5"],
            "graders": [{"type": "deterministic", "ref": "graders/deterministic.json"}],
            "acceptance": {
                "min_quality_score": 80,
                "max_human_minutes": 10,
                "external_receipt_required": False,
            },
        },
        "experiment": {
            "design": "paired_controlled",
            "arms": ["host_only", "host_plus_ovo"],
            "repetitions": 3,
            "fresh_session": True,
            "matched_inputs": True,
            "randomized_order": True,
        },
        "environment": {
            "input_class": "synthetic",
            "external_writes": "disabled",
            "network_policy": "none",
        },
        "ownership": {"scenario_owner": "askovo", "evaluator_owner": "ovo_lab"},
    }
    doc.update(overrides)
    return doc


def run_doc(**overrides) -> Dict[str, Any]:
    doc = {
        "schema": "ovo.eval-run/1",
        "run_id": "RUN-TEST-001",
        "scenario_id": "A-S01",
        "case_id": "A-S01-CASE-001",
        "experiment_id": "EXP-TEST",
        "arm": "host_plus_ovo",
        "repetition_index": 1,
        "environment": {
            "type": "sandbox",
            "input_class": "synthetic",
            "fresh_session": True,
            "session_kind": "first_use",
            "external_writes": "disabled",
            "network_policy": "none",
        },
        "host": {"name": "codex", "session_ref": "runs/RUN-TEST-001/stdout.log"},
        "product": {"name": "askovo"},
        "run_status": "COMPLETED",
        "verdict": "UNCHECKED",
        "user_acceptance": "PENDING",
        "business_outcome": "UNKNOWN",
        "evidence_status": "CURRENT",
        "hard_gates": gates(),
        "metrics": {"wall_seconds": 12},
        "evidence_refs": ["runs/RUN-TEST-001/stdout.log"],
        "failure_ids": [],
        "started_at": "2026-12-01T10:00:00+08:00",
        "finished_at": "2026-12-01T10:00:12+08:00",
        "notes": "session completed; not graded",
    }
    doc.update(overrides)
    return doc


def passing_run(**overrides) -> Dict[str, Any]:
    doc = run_doc(verdict="PASS", hard_gates=gates("PASS"), notes="passed")
    doc.update(overrides)
    return doc


def write_json(path: Path, payload: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path
