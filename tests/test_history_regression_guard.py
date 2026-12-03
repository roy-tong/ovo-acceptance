from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_history_regression.py"

spec = importlib.util.spec_from_file_location("run_history_regression", SCRIPT)
run_history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_history)


class HistoryRegressionGuardTest(unittest.TestCase):
    def test_missing_requested_case_is_reported(self) -> None:
        selected, missing = run_history.select_cases(
            [Path("A-S09-CASE-701"), Path("G-S07-CASE-701")],
            ["A-S09-CASE-701", "NO-SUCH-CASE"])
        self.assertEqual([path.name for path in selected], ["A-S09-CASE-701"])
        self.assertEqual(missing, ["NO-SUCH-CASE"])

    def test_zero_cases_is_not_a_pass(self) -> None:
        summary = {"cases": []}
        run_history.finalize_summary(summary, registered_total=9, missing=[])
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["total"], 0)
        self.assertTrue(summary["suite_errors"])

    def test_case_with_no_checks_is_not_a_pass(self) -> None:
        summary = {"cases": [{"case_id": "X", "status": "passed",
                              "passed": 0, "total": 0, "failed_checks": []}]}
        run_history.finalize_summary(summary, registered_total=1, missing=[])
        self.assertEqual(summary["cases"][0]["status"], "error")
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["failed"], 1)

    def test_cli_unknown_case_exits_nonzero(self) -> None:
        if not (ROOT / "benchmarks-private" / "cases").is_dir():
            self.skipTest("private history cases are not present in this checkout")
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run(
                [sys.executable, str(SCRIPT), "--out", tmp,
                 "--case", "NO-SUCH-CASE"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=120)
            self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
            summary = json.loads((Path(tmp) / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["missing_case_ids"], ["NO-SUCH-CASE"])
            self.assertFalse(summary["ok"])
            self.assertEqual(summary["total"], 0)


if __name__ == "__main__":
    unittest.main()
