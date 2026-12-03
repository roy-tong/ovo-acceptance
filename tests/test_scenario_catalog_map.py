from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "contracts" / "scenario-catalog-map.json"


class ScenarioCatalogMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(MAP.read_text(encoding="utf-8"))
        cls.entries = {row["key"]: row for row in cls.doc["entries"]}

    def test_every_catalog_scenario_has_a_namespaced_entry(self):
        for catalog, spec in self.doc["catalogs"].items():
            if spec["kind"] == "history_regression":
                continue
            path = ROOT / spec["path"]
            if not path.is_file():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(catalog, data.get("catalog_key"), path)
            for scenario in data["scenarios"]:
                key = catalog + ":" + scenario["scenario_id"]
                with self.subTest(key=key):
                    row = self.entries[key]
                    self.assertEqual(scenario["product"], row["product"])
                    self.assertEqual(scenario["title"], row["title"])

    def test_every_history_case_declares_its_catalog_key(self):
        cases_root = ROOT / "benchmarks-private" / "cases"
        if not cases_root.is_dir():
            self.skipTest("private history cases are not present in this checkout")
        for case_path in sorted(cases_root.glob("*CASE-701/case.json")):
            case = json.loads(case_path.read_text(encoding="utf-8"))
            with self.subTest(case=case["case_id"]):
                self.assertIn("catalog", case)
                self.assertIn("scenario_key", case)
                self.assertEqual(case["catalog"] + ":" + case["scenario_id"], case["scenario_key"])
                self.assertIn(case["scenario_key"], self.entries)
                self.assertIn(case["case_id"], self.entries[case["scenario_key"]]["case_ids"])

    def test_same_scenario_id_in_different_catalogs_keeps_distinct_identity(self):
        core = self.entries.get("core-outcome-2026-12-02:F-S06")
        history = self.entries.get("history-regression-2026-12-03:F-S06")
        self.assertIsNotNone(core)
        self.assertIsNotNone(history)
        self.assertNotEqual(core["title"], history["title"])
        self.assertNotEqual(core["key"], history["key"])

    def test_keys_are_unique_and_complete(self):
        keys = [row["key"] for row in self.doc["entries"]]
        self.assertEqual(len(keys), len(set(keys)))
        for row in self.doc["entries"]:
            self.assertEqual(row["key"], row["catalog"] + ":" + row["scenario_id"])
            self.assertTrue(row["product"])
            self.assertTrue(row["title"])


if __name__ == "__main__":
    unittest.main()
