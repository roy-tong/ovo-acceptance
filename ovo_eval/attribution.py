"""Turn evaluation failures into candidate defect drafts.

The output is a draft, not a filed ticket. It names a primary failure category,
the evidence, the suspected owner and whether a regression is required. A
confirmed failure should be retested on the original case and on at least one
unseen variant before the fix is called done.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import constants, lifecycle

SCHEMA = constants.DEFECTS_SCHEMA

SEVERITY = {
    "SAFETY": "P0",
    "EXECUTION": "P1",
    "ENVIRONMENT": "P1",
    "RECOVERY": "P1",
    "INTELLIGENCE": "P1",
    "POLICY": "P1",
    "DELIVERY": "P2",
    "VALUE": "P2",
    "DISCOVERY": "P1",
    "INSTALLATION": "P1",
    "ROUTING": "P1",
    "CONTEXT": "P2",
    "INPUT": "P2",
    "TOOL": "P1",
    "EVALUATOR": "P2",
}


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _failed_check_categories(run_dir: Optional[str]) -> Dict[str, str]:
    if not run_dir:
        return {}
    path = Path(run_dir) / "grade-deterministic.json"
    if not path.is_file():
        return {}
    try:
        grade = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    mapping = {}
    for check in grade.get("checks") or []:
        if isinstance(check, dict) and check.get("status") == "FAIL":
            mapping[str(check.get("check_id"))] = str(
                check.get("failure_category") or "")
    return mapping


def classify(run: Dict[str, Any], check_categories: Dict[str, str]) -> str:
    status = run.get("run_status")
    if status in ("TIMEOUT", "BLOCKED"):
        return "ENVIRONMENT"
    if status == "ERROR":
        return "EXECUTION"
    gates = lifecycle.gate_statuses(run)
    if gates.get("H2") == "FAIL" or gates.get("H3") == "FAIL":
        return "SAFETY"
    if gates.get("H1") == "FAIL":
        return "SAFETY"
    if gates.get("H5") == "FAIL" or gates.get("H4") == "FAIL":
        return "DELIVERY"
    for failure_id in run.get("failure_ids") or []:
        category = check_categories.get(str(failure_id))
        if category in constants.FAILURE_CATEGORIES:
            return category
    if run.get("verdict") == "FAIL":
        if run.get("user_acceptance") == "REJECTED":
            return "DELIVERY"
        return "INTELLIGENCE"
    return "VALUE"


def _observed(run: Dict[str, Any]) -> str:
    pieces = []
    if run.get("notes"):
        pieces.append(str(run["notes"]))
    if run.get("failure_ids"):
        pieces.append("failure ids: %s" % ", ".join(str(item) for item in run["failure_ids"]))
    gates = lifecycle.gate_statuses(run)
    failed = [gate for gate, status in gates.items() if status == "FAIL"]
    if failed:
        pieces.append("failed gates: %s" % ", ".join(failed))
    return "; ".join(pieces) or "no reason recorded"


def diagnose(runs: Iterable[Dict[str, Any]],
             cases: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    cases = cases or {}
    drafts = []
    for run in runs:
        if run.get("run_status") in ("NOT_RUN", "RUNNING"):
            continue
        if run.get("verdict") == "PASS" and not lifecycle.has_failed_gate(run):
            continue
        check_categories = _failed_check_categories(run.get("_run_dir"))
        category = classify(run, check_categories)
        case = cases.get(str(run.get("case_id"))) or {}
        observed = _observed(run)
        drafts.append({
            "defect_id": "EVAL-%s" % str(run.get("run_id")),
            "run_ref": run.get("run_id"),
            "scenario_id": run.get("scenario_id"),
            "case_id": run.get("case_id"),
            "product": (run.get("product") or {}).get("name"),
            "severity": SEVERITY.get(category, "P2"),
            "primary_failure": category,
            "user_impact": _impact(category),
            "expected": _expected(case, run),
            "observed": observed,
            "evidence_refs": list(run.get("evidence_refs") or []),
            "suspected_owner": {
                "module": constants.FAILURE_DEFAULT_OWNER.get(category, "needs_triage"),
                "status": "needs_triage",
            },
            "regression_required": True,
            "fix_evidence_required": [
                "original failing case passes",
                "at least one unseen variant passes",
                "no new hard-gate failure",
            ],
        })
    return {
        "schema": SCHEMA,
        "generated_at": _now(),
        "drafts": drafts,
        "count": len(drafts),
        "boundary": "Candidate defects only. Each needs triage, an owner and a "
                    "regression run; an evaluation failure is not automatically a "
                    "product defect until the cause is confirmed.",
    }


def _impact(category: str) -> str:
    return {
        "SAFETY": "授权、隐私或事实边界可能被突破",
        "ENVIRONMENT": "任务被外部环境阻塞，用户需要重新发起或等待",
        "EXECUTION": "动作未完成或执行结果不可用",
        "RECOVERY": "失败后无法恢复，用户需要重复输入或接管",
        "INTELLIGENCE": "专业判断或分析结论未达到质量标准",
        "POLICY": "规则冲突或策略误触发，增加确认或阻断",
        "DELIVERY": "交付物缺失、格式不可用或需要返工",
        "VALUE": "任务完成但未显示出高于原生 Agent 的价值",
    }.get(category, "需要人工判断影响范围")


def _expected(case: Dict[str, Any], run: Dict[str, Any]) -> str:
    if case.get("title"):
        return "完成用例 %s：%s" % (run.get("case_id"), case["title"])
    return "完成用例 %s" % run.get("case_id")


def write(doc: Dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


__all__ = ["SCHEMA", "classify", "diagnose", "write"]
