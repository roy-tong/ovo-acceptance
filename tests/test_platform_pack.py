import unittest

from ovo_content import platforms


class PlatformPackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = platforms.load_pack()

    def test_pack_has_no_structural_errors(self):
        self.assertEqual([], platforms.validate_pack(self.pack))

    def test_first_slice_has_three_platforms_and_forty_five_rules(self):
        stats = platforms.stats(self.pack)
        self.assertEqual(3, stats["platforms"])
        self.assertEqual(45, stats["rules"])
        self.assertEqual({"growovo": 25, "folovo": 20}, stats["by_origin"])

    def test_xiaohongshu_keeps_two_scoped_defaults(self):
        rules = [rule for rule in platforms.iter_rules(self.pack)
                 if rule["platform"] == "xiaohongshu" and rule["rule_id"].endswith("limit.body")]
        growovo = next(rule for rule in rules if rule["origin"] == "growovo")
        folovo = next(rule for rule in rules if rule["origin"] == "folovo")
        self.assertEqual({"min": 300, "max": 700}, growovo["value"])
        self.assertFalse(growovo["official_limit"])
        self.assertEqual({"min": 300, "max": 900, "default": 600}, folovo["value"])
        self.assertEqual(["editorial_insight"], folovo["intent"])

    def test_diff_has_scope_differences_but_no_hard_conflict(self):
        result = platforms.diff(self.pack)
        self.assertEqual(0, result["counts"]["conflict"])
        self.assertGreaterEqual(result["counts"]["scope_diff"], 4)
        self.assertEqual(0, result["counts"]["missing_source"])

    def test_every_rule_has_a_review_date_after_the_pack_review(self):
        for rule in platforms.iter_rules(self.pack):
            self.assertGreater(rule["review_after"], self.pack["registry"]["reviewed_at"],
                               rule["rule_id"])

    def test_hard_rules_are_not_overridable(self):
        for rule in platforms.iter_rules(self.pack):
            if rule["kind"] == "hard":
                self.assertFalse(rule["overridable"], rule["rule_id"])

    def test_intent_filter_excludes_editorial_defaults(self):
        selected = platforms.select(self.pack, platform="xiaohongshu",
                                    artifact_type="social_post", intent="product_adoption")
        ids = {rule["rule_id"] for rule in selected}
        self.assertIn("growovo.xiaohongshu.limit.body", ids)
        self.assertNotIn("folovo.xiaohongshu.limit.body", ids)

    def test_digest_is_stable_across_loads(self):
        again = platforms.load_pack()
        self.assertEqual(platforms.pack_digest(self.pack), platforms.pack_digest(again))
        self.assertTrue(platforms.pack_digest(self.pack).startswith("sha256:"))


if __name__ == "__main__":
    unittest.main()
