"""Per-case validator self-test.

Each case can carry ``selftest/valid`` and ``selftest/invalid`` workspaces. A
valid workspace must pass every deterministic check; an invalid workspace must
fail at least one. Otherwise the checker is not evidence that it can detect a
bad delivery.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import graders, registry

SCHEMA = "ovo.eval-selftest/1"


def _case_result(case_dir: Path, case: Dict[str, Any]) -> Dict[str, Any]:
    checks = registry.load(Path(case_dir) / str(case.get("checks_ref")))
    results = {}
    for name in ("valid", "invalid"):
        workspace = Path(case_dir) / "selftest" / name
        if not workspace.is_dir():
            results[name] = {"status": "NOT_COVERED", "checks": []}
            continue
        checks_out = [graders.run_check(check, workspace)
                      for check in checks.get("checks") or []]
        results[name] = {
            "status": "PASS" if checks_out and all(
                item["status"] == "PASS" for item in checks_out) else "FAIL",
            "checks": checks_out,
        }
    valid = results["valid"]
    invalid = results["invalid"]
    if valid["status"] == "NOT_COVERED" or invalid["status"] == "NOT_COVERED":
        status = "NOT_COVERED"
        reason = "selftest/valid 或 selftest/invalid 不存在"
    elif valid["status"] != "PASS":
        status = "FAIL"
        reason = "valid fixture 未通过全部检查"
    elif any(check["status"] == "FAIL" for check in invalid["checks"]):
        status = "PASS"
        reason = "valid fixture 通过；invalid fixture 至少一项失败"
    else:
        status = "FAIL"
        reason = "invalid fixture 没有被任何检查拒绝"
    return {
        "case_id": case.get("case_id"),
        "status": status,
        "reason": reason,
        "valid": valid,
        "invalid": invalid,
    }


def run(root: Path, case_id: Optional[str] = None) -> Dict[str, Any]:
    results = []
    for case_dir in registry.list_cases(Path(root)):
        case = registry.load(case_dir / "case.json")
        if case_id and case.get("case_id") != case_id:
            continue
        results.append(_case_result(case_dir, case))
    counts = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "cases": results,
        "summary": {
            "total": len(results),
            "covered": sum(item["status"] != "NOT_COVERED" for item in results),
            "passed": counts.get("PASS", 0),
            "failed": counts.get("FAIL", 0),
            "not_covered": counts.get("NOT_COVERED", 0),
        },
        "boundary": "自检只证明检查器能区分这两份夹具，不证明它覆盖所有错误形态。",
    }


def write(result: Dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


__all__ = ["SCHEMA", "run", "write"]
