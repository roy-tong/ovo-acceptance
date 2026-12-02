from __future__ import annotations

import unittest
from pathlib import Path

from ovo_eval import experiment

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


class PlanTest(unittest.TestCase):
    def test_flagship_plan_allocates_forty_eight_sessions(self):
        plan = experiment.build_plan(
            BENCH, suite_id="flagship", hosts=["codex", "claude-code"],
            arms=["host-only", "host-plus-ovo"], repetitions=3, seed=7,
            experiment_id="EXP-UNIT-001")
        expected = len(plan["cases"]) * 2 * 2 * 3
        self.assertEqual(expected, len(plan["runs"]))
        self.assertEqual([], experiment.validate_plan(plan))
        self.assertEqual(expected, plan["budget"]["agent_sessions"])
        self.assertIsNone(plan["budget"]["estimated_cost"])
        self.assertEqual(expected, len({run["run_id"] for run in plan["runs"]}))
        self.assertEqual(list(range(expected)), sorted(run["order_index"] for run in plan["runs"]))
        for case_id in plan["cases"]:
            self.assertEqual(12, sum(1 for run in plan["runs"]
                                     if run["case_id"] == case_id))

    def test_product_and_host_versions_are_pinned(self):
        plan = experiment.build_plan(
            BENCH, suite_id="flagship", hosts=["codex"], arms=["host-only"],
            repetitions=1, product_versions={"askovo": "2.26.1"},
            host_models={"codex": "model-a"}, experiment_id="EXP-PIN")
        askovo = next(run for run in plan["runs"] if run["product"] == "askovo")
        self.assertEqual("2.26.1", askovo["product_version"])
        self.assertEqual("model-a", askovo["model"])

    def test_arm_aliases_normalize(self):
        self.assertEqual("host_only", experiment.normalize_arm("baseline"))
        self.assertEqual("host_plus_ovo", experiment.normalize_arm("host-plus-ovo"))
        self.assertEqual("host_plus_public_prompt",
                         experiment.normalize_arm("host-plus-public-prompt"))

    def test_duplicate_run_ids_are_rejected(self):
        plan = experiment.build_plan(
            BENCH, suite_id="flagship", hosts=["manual"],
            arms=["host-only"], repetitions=1, experiment_id="EXP-UNIT-002")
        plan["runs"][1]["run_id"] = plan["runs"][0]["run_id"]
        self.assertIn("RUN_ID", [item["code"] for item in experiment.validate_plan(plan)])

    def test_planned_suite_is_not_runnable(self):
        data = experiment.registry.load_catalog(BENCH)
        planned = [name for name, suite in data["suites"].items()
                   if suite.get("status") == "planned"]
        if not planned:
            self.skipTest("all suites are now ready")
        with self.assertRaises(ValueError):
            experiment.build_plan(BENCH, suite_id=planned[0], hosts=["manual"],
                                  arms=["host-only"], repetitions=1)


if __name__ == "__main__":
    unittest.main()
