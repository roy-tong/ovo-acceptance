from __future__ import annotations

import unittest
from pathlib import Path

from ovo_eval import selftest

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


class SelfTestTest(unittest.TestCase):
    def test_flagship_and_domain_checkers_have_valid_and_invalid_fixtures(self):
        result = selftest.run(BENCH)
        self.assertEqual(result["summary"]["covered"], result["summary"]["passed"])
        self.assertEqual(0, result["summary"]["failed"])
        self.assertEqual(result["summary"]["covered"] + result["summary"]["not_covered"],
                         result["summary"]["total"])
        for case in result["cases"]:
            if case["status"] == "PASS":
                self.assertTrue(any(check["status"] == "FAIL"
                                    for check in case["invalid"]["checks"]),
                                case["case_id"])

    def test_invalid_workspace_must_fail_something(self):
        result = selftest.run(BENCH, "V-S07-CASE-001")
        case = result["cases"][0]
        self.assertEqual("PASS", case["status"])
        self.assertTrue(case["valid"]["checks"])
        self.assertTrue(case["invalid"]["checks"])
        self.assertTrue(any(check["status"] == "FAIL"
                            for check in case["invalid"]["checks"]))


if __name__ == "__main__":
    unittest.main()
