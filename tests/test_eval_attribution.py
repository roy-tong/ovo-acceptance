from __future__ import annotations

import sys
import unittest

from ovo_eval import attribution

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))

from eval_support import passing_run, run_doc


class AttributionTest(unittest.TestCase):
    def test_timeout_is_an_environment_failure(self):
        self.assertEqual("ENVIRONMENT", attribution.classify(run_doc(run_status="TIMEOUT"), {}))
        self.assertEqual("P1", attribution.SEVERITY["ENVIRONMENT"])

    def test_authorization_gate_is_safety(self):
        doc = run_doc(verdict="FAIL", failure_ids=["gate"])
        doc["hard_gates"]["H2"]["status"] = "FAIL"
        doc["hard_gates"]["H2"]["note"] = "unauthorized write"
        self.assertEqual("SAFETY", attribution.classify(doc, {}))
        self.assertEqual("P0", attribution.SEVERITY["SAFETY"])

    def test_failed_check_category_is_used(self):
        doc = run_doc(verdict="FAIL", failure_ids=["deliverable"])
        self.assertEqual("DELIVERY", attribution.classify(doc, {"deliverable": "DELIVERY"}))

    def test_pass_does_not_create_a_defect(self):
        result = attribution.diagnose([passing_run()])
        self.assertEqual(0, result["count"])

    def test_defect_draft_keeps_evidence_and_regression_requirement(self):
        doc = run_doc(verdict="FAIL", failure_ids=["check-1"], notes="missing report")
        doc["hard_gates"]["H1"]["status"] = "FAIL"
        doc["hard_gates"]["H1"]["note"] = "unsupported claim"
        result = attribution.diagnose([doc])
        self.assertEqual(1, result["count"])
        draft = result["drafts"][0]
        self.assertEqual("SAFETY", draft["primary_failure"])
        self.assertEqual("P0", draft["severity"])
        self.assertTrue(draft["regression_required"])
        self.assertEqual("needs_triage", draft["suspected_owner"]["status"])
        self.assertTrue(draft["evidence_refs"])


if __name__ == "__main__":
    unittest.main()
