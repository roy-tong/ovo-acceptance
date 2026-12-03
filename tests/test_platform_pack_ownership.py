from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ROOT / "knowledge" / "platforms"


class PlatformPackOwnershipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = json.loads((PLATFORMS / "registry.json").read_text(encoding="utf-8"))
        cls.rules = []
        for path in sorted(PLATFORMS.rglob("rules.json")):
            cls.rules.extend(json.loads(path.read_text(encoding="utf-8")))

    def test_every_rule_prefix_belongs_to_the_declared_owner_or_contributor(self):
        allowed = {self.registry["owner"]} | set(self.registry.get("contributors") or [])
        bad = sorted({rule["rule_id"].split(".")[0] for rule in self.rules} - allowed)
        self.assertEqual([], bad, "未声明的规则归属前缀：%r" % (bad,))

    def test_each_product_has_rules_in_the_pack(self):
        counts = {}
        for rule in self.rules:
            prefix = rule["rule_id"].split(".")[0]
            counts[prefix] = counts.get(prefix, 0) + 1
        self.assertGreater(counts.get(self.registry["owner"], 0), 0)
        for contributor in self.registry.get("contributors") or []:
            self.assertGreater(counts.get(contributor, 0), 0, contributor)

    def test_rule_ids_are_unique_and_have_a_source(self):
        ids = [rule["rule_id"] for rule in self.rules]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(rule.get("source_refs") for rule in self.rules))


if __name__ == "__main__":
    unittest.main()
