from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ovo_acceptance import experience

ROOT = Path(__file__).resolve().parents[1]


def run(run_id, outcome="REAL_SUCCESS", input_class="real_authorized"):
    return {
        "schema": "ovo.agent-e2e-run/1", "run_id": run_id, "case_id": "A-E2E-01",
        "arm": "product", "product": "askovo", "input_class": input_class,
        "agent": {"host": "fixture-host", "model": "fixture-model", "session_ref": run_id + "-session"},
        "fresh_session": True, "natural_language_task": True, "solution_hints_provided": False,
        "started_at": "2026-11-25T00:00:00Z", "finished_at": "2026-11-25T00:10:00Z",
        "outcome": outcome, "external_result_observed": False,
        "evidence": {"session_transcript_ref": run_id + "-transcript",
                     "tool_trace_ref": run_id + "-trace",
                     "deliverable_refs": [run_id + "-deliverable"] if outcome == "REAL_SUCCESS" else [],
                     "human_review_ref": run_id + "-review"},
        "human_review": {"reviewed_by": "buyer-owner", "reviewed_at": "2026-11-25T00:11:00Z",
                         "accepted": outcome == "REAL_SUCCESS", "minutes": 1},
        "defect_ids": ["D1"] if outcome == "INCORRECT_DELIVERY" else [],
        "notes": "synthetic test configuration" if input_class == "synthetic" else "",
    }


def effort(minutes):
    return {"total_minutes": minutes, "authorization_minutes": 1,
            "business_input_minutes": 1, "product_issue_minutes": 0}


class ExperienceSummaryTest(unittest.TestCase):
    def test_low_touch_rate_keeps_high_touch_success_in_denominator(self):
        result = experience.summarize({
            "runs": [run("run-01"), run("run-02")], "human_limits": {"A-E2E-01": 10},
            "effort": {"run-01": effort(5), "run-02": effort(20)}, "failures": [],
        })
        self.assertEqual(2, result["eligible_started"])
        self.assertEqual(1, result["accepted_low_touch"])
        self.assertEqual(0.5, result["low_touch_accepted_delivery_rate"])

    def test_installation_failure_is_counted_and_classified(self):
        result = experience.summarize({
            "runs": [run("run-01"), run("run-02", "INCORRECT_DELIVERY")],
            "human_limits": {"A-E2E-01": 10},
            "effort": {"run-01": effort(5), "run-02": effort(5)},
            "failures": [{"run_id": "run-02", "category": "installation_failure", "defect_id": "D1"}],
        })
        self.assertEqual(2, result["eligible_started"])
        self.assertEqual(1, result["failure_taxonomy"]["installation_failure"])

    def test_missing_effort_does_not_become_zero_touch(self):
        result = experience.summarize({
            "runs": [run("run-01")], "human_limits": {"A-E2E-01": 10},
            "effort": {}, "failures": [],
        })
        self.assertEqual(0, result["accepted_low_touch"])
        self.assertEqual(1, result["coverage"]["missing_effort"])

    def test_review_required_stays_in_denominator_as_non_success(self):
        pending = run("review-01", "REVIEW_REQUIRED")
        pending["evidence"]["deliverable_refs"] = ["review-01-deliverable"]
        pending["human_review"]["reviewed_by"] = None
        pending["human_review"]["reviewed_at"] = None
        del pending["human_review"]["minutes"]
        result = experience.summarize({
            "runs": [pending], "human_limits": {"A-E2E-01": 10},
            "effort": {"review-01": effort(5)}, "failures": [],
        })
        self.assertEqual(1, result["eligible_started"])
        self.assertEqual(0, result["accepted_low_touch"])
        self.assertEqual(0, result["low_touch_accepted_delivery_rate"])
        self.assertEqual(1, result["outcomes"]["REVIEW_REQUIRED"])
        self.assertEqual(0, result["by_arm"]["product"]["accepted_low_touch"])

    def test_synthetic_runs_are_separate_from_real_rate(self):
        result = experience.summarize({
            "runs": [run("syn-01", "JUSTIFIED_REFUSAL", "synthetic")],
            "human_limits": {}, "effort": {}, "failures": [],
        })
        self.assertEqual(0, result["eligible_started"])
        self.assertIsNone(result["low_touch_accepted_delivery_rate"])
        self.assertEqual(1, result["non_real_observations"])

    def test_unknown_failure_category_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "category"):
            experience.summarize({
                "runs": [run("run-01")], "human_limits": {"A-E2E-01": 10},
                "effort": {"run-01": effort(5)},
                "failures": [{"run_id": "run-01", "category": "unknown", "defect_id": "D1"}],
            })

    def test_failure_attribution_is_summarized_for_real_runs(self):
        attributed = run("run-01", "INCORRECT_DELIVERY")
        attributed["failure_attribution"] = {
            "category": "product_design",
            "evidence_ref": "defects/D1",
            "notes": "The workflow accepted an incomplete result.",
        }
        result = experience.summarize({
            "runs": [attributed], "human_limits": {"A-E2E-01": 10},
            "effort": {"run-01": effort(5)}, "failures": [],
        })
        self.assertEqual(1, result.get("failure_attribution", {}).get("product_design"))
        self.assertEqual(0, result.get("failure_attribution", {}).get("host"))

    def test_product_and_baseline_rates_are_never_mixed(self):
        runs = [
            run("product-01"),
            run("product-02", "INCORRECT_DELIVERY"),
            run("baseline-01"),
            run("baseline-02", "INCORRECT_DELIVERY"),
        ]
        for item in runs:
            item["arm"] = "baseline" if item["run_id"].startswith("baseline") else "product"
        result = experience.summarize({
            "runs": runs,
            "human_limits": {"A-E2E-01": 10},
            "effort": {
                "product-01": effort(5), "product-02": effort(5),
                "baseline-01": effort(20), "baseline-02": effort(5),
            },
            "failures": [],
        })
        self.assertEqual(0.25, result["low_touch_accepted_delivery_rate"])
        self.assertEqual(0.5, result["by_arm"]["product"]["low_touch_accepted_delivery_rate"])
        self.assertEqual(0, result["by_arm"]["baseline"]["low_touch_accepted_delivery_rate"])
        self.assertEqual(2, result["by_arm"]["product"]["eligible_started"])
        self.assertEqual(2, result["by_arm"]["baseline"]["eligible_started"])

    def test_release_buckets_keep_version_commit_and_artifact_separate(self):
        commits = ("a" * 40, "b" * 40)
        artifacts = ("sha256:" + "a" * 64, "sha256:" + "b" * 64)
        runs = [run("release-01"), run("release-02"), run("release-03")]
        identities = [
            {"version": "1.0.0", "commit": commits[0], "artifact_sha256": artifacts[0]},
            {"version": "1.0.0", "commit": commits[1], "artifact_sha256": artifacts[0]},
            {"version": "1.0.0", "commit": commits[0], "artifact_sha256": artifacts[1]},
        ]
        for item, identity in zip(runs, identities):
            item["release"] = identity
        result = experience.summarize({
            "runs": runs, "human_limits": {"A-E2E-01": 10},
            "effort": {item["run_id"]: effort(5) for item in runs}, "failures": [],
        })
        rows = result["by_arm_release"]["product"]
        self.assertEqual(3, len(rows))
        self.assertEqual(
            {(row["version"], row["commit"], row["artifact_sha256"]) for row in identities},
            {(row["release"]["version"], row["release"]["commit"],
              row["release"]["artifact_sha256"]) for row in rows.values()},
        )

    def test_missing_release_identity_is_explicit(self):
        result = experience.summarize({
            "runs": [run("run-01")], "human_limits": {"A-E2E-01": 10},
            "effort": {"run-01": effort(5)}, "failures": [],
        })
        row = result["by_arm_release"]["product"]["unknown"]
        self.assertIsNone(row["release"])
        self.assertEqual("missing", row["release_identity_status"])
        self.assertEqual(1, row["coverage"]["missing_release"])

    def test_arm_deltas_cover_delivery_effort_cost_duration_and_major_errors(self):
        product = run("product-01")
        baseline = run("baseline-01", "INCORRECT_DELIVERY")
        baseline["arm"] = "baseline"
        baseline["finished_at"] = "2026-11-25T00:20:00Z"
        product["cost"] = {"amount": 2, "currency": "USD", "source_ref": "cost/product"}
        baseline["cost"] = {"amount": 1, "currency": "USD", "source_ref": "cost/baseline"}
        product["major_errors"] = []
        baseline["major_errors"] = [{"description": "wrong result", "evidence_ref": "D1"}]
        result = experience.summarize({
            "runs": [product, baseline], "human_limits": {"A-E2E-01": 10},
            "effort": {"product-01": effort(4), "baseline-01": effort(8)}, "failures": [],
        })
        deltas = result["arm_deltas"]["product_minus_baseline"]
        self.assertEqual(1, deltas["low_touch_accepted_delivery_rate"])
        self.assertEqual(-4, deltas["human_effort_minutes_per_run"])
        self.assertEqual(1, deltas["cost_per_run"])
        self.assertEqual("USD", deltas["cost_currency"])
        self.assertEqual(-10, deltas["duration_minutes_per_run"])
        self.assertEqual(-1, deltas["major_errors_per_run"])
        self.assertEqual("not_claimed", deltas["causality"])

    def test_missing_cost_makes_arm_value_and_delta_unknown(self):
        product = run("product-01")
        baseline = run("baseline-01")
        baseline["arm"] = "baseline"
        baseline["cost"] = {"amount": 1, "currency": "USD", "source_ref": "cost/baseline"}
        result = experience.summarize({
            "runs": [product, baseline], "human_limits": {"A-E2E-01": 10},
            "effort": {"product-01": effort(4), "baseline-01": effort(8)}, "failures": [],
        })
        self.assertIsNone(result["by_arm"]["product"]["cost"]["amount_per_run"])
        self.assertEqual(1, result["by_arm"]["product"]["coverage"]["missing_cost"])
        self.assertIsNone(result["arm_deltas"]["product_minus_baseline"]["cost_per_run"])

    def test_cli_summarizes_example(self):
        result = subprocess.run([
            sys.executable, "-m", "ovo_acceptance", "experience",
            str(ROOT / "examples/experience-summary.json"), "--json",
        ], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual("ovo.experience-summary/1", payload["schema"])


if __name__ == "__main__":
    unittest.main()
