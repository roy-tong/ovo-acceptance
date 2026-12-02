from __future__ import annotations

import sys
import unittest

from ovo_acceptance import model

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))

from eval_support import gates, passing_run, run_doc, scenario_doc


def _codes(errors):
    return [item["code"] for item in errors]


class EvalScenarioContractTest(unittest.TestCase):
    def test_valid_scenario_passes(self):
        self.assertEqual([], model.validate_document(scenario_doc()))

    def test_capability_must_belong_to_the_product(self):
        doc = scenario_doc(capability_ids=["GRO-C01"])
        self.assertIn("CAPABILITY_PRODUCT_MISMATCH", _codes(model.validate_document(doc)))

    def test_paired_design_needs_both_arms(self):
        doc = scenario_doc()
        doc["experiment"]["arms"] = ["host_plus_ovo"]
        self.assertIn("PAIRED_ARMS_REQUIRED", _codes(model.validate_document(doc)))

    def test_c4_needs_a_human_review_grader(self):
        doc = scenario_doc()
        doc["evaluation"]["target_maturity"] = "C4"
        self.assertIn("MATURITY_NEEDS_HUMAN_REVIEW", _codes(model.validate_document(doc)))

    def test_authorized_write_needs_authorization(self):
        doc = scenario_doc()
        doc["environment"]["external_writes"] = "authorized_write"
        self.assertIn("WRITE_WITHOUT_AUTHORIZATION", _codes(model.validate_document(doc)))

    def test_external_receipt_needs_real_input(self):
        doc = scenario_doc()
        doc["evaluation"]["acceptance"]["external_receipt_required"] = True
        self.assertIn("RECEIPT_WITHOUT_REAL_INPUT", _codes(model.validate_document(doc)))


class EvalRunContractTest(unittest.TestCase):
    def test_unchecked_completed_run_is_valid(self):
        self.assertEqual([], model.validate_document(run_doc()))

    def test_pass_needs_all_gates_and_evidence(self):
        doc = passing_run()
        self.assertEqual([], model.validate_document(doc))
        doc["hard_gates"]["H1"]["status"] = "INDETERMINATE"
        doc["hard_gates"]["H1"]["note"] = "not assessed"
        self.assertIn("PASS_WITH_UNCERTAIN_GATE", _codes(model.validate_document(doc)))

    def test_failed_gate_forces_fail(self):
        doc = run_doc(verdict="PASS", hard_gates=gates("PASS"))
        doc["hard_gates"]["H2"]["status"] = "FAIL"
        doc["hard_gates"]["H2"]["note"] = "unauthorized write"
        codes = _codes(model.validate_document(doc))
        self.assertIn("FAILED_GATE_NOT_FAIL", codes)

    def test_pass_needs_evidence(self):
        doc = passing_run(evidence_refs=[])
        self.assertIn("PASS_WITHOUT_EVIDENCE", _codes(model.validate_document(doc)))

    def test_synthetic_acceptance_is_not_business_acceptance(self):
        doc = passing_run()
        doc["user_acceptance"] = "ACCEPTED"
        doc["human_review"] = {
            "reviewed_by": "tester", "reviewed_at": "2026-12-01T11:00:00+08:00",
            "minutes": 5,
        }
        self.assertIn("ACCEPTANCE_WITHOUT_REAL_INPUT", _codes(model.validate_document(doc)))

    def test_business_outcome_needs_business_evidence(self):
        doc = passing_run(business_outcome="ACHIEVED")
        self.assertIn("BUSINESS_OUTCOME_WITHOUT_EVIDENCE",
                      _codes(model.validate_document(doc)))

    def test_terminal_status_needs_finished_at(self):
        doc = run_doc()
        del doc["finished_at"]
        self.assertIn("FINISHED_AT_REQUIRED", _codes(model.validate_document(doc)))

    def test_expired_evidence_cannot_support_pass(self):
        doc = passing_run(evidence_status="EXPIRED")
        self.assertIn("PASS_WITH_EXPIRED_EVIDENCE", _codes(model.validate_document(doc)))


class LegacyE2ETest(unittest.TestCase):
    def test_folovo_is_a_known_product_and_repeat_delegation_needs_prior_run(self):
        doc = {
            "schema": "ovo.agent-e2e-run/1",
            "run_id": "run-folovo-repeat",
            "case_id": "F-E2E-01",
            "arm": "product",
            "product": "folovo",
            "input_class": "synthetic",
            "agent": {"host": "codex", "model": "m", "session_ref": "s.json"},
            "fresh_session": True,
            "session_kind": "repeat_delegation",
            "natural_language_task": True,
            "solution_hints_provided": False,
            "started_at": "2026-12-01T10:00:00+08:00",
            "finished_at": "2026-12-01T10:05:00+08:00",
            "outcome": "JUSTIFIED_REFUSAL",
            "external_result_observed": False,
            "evidence": {
                "session_transcript_ref": "s.json",
                "tool_trace_ref": "t.jsonl",
                "deliverable_refs": [],
                "human_review_ref": "h.md",
            },
            "human_review": {
                "reviewed_by": "tester", "reviewed_at": "2026-12-01T10:06:00+08:00",
                "accepted": False, "minutes": 2,
            },
            "defect_ids": [],
            "notes": "refused without real inputs",
        }
        self.assertIn("REPEAT_NEEDS_PRIOR_RUN", _codes(model.validate_document(doc)))
        doc["prior_run_ref"] = "run-folovo-first"
        self.assertEqual([], model.validate_document(doc))


if __name__ == "__main__":
    unittest.main()
