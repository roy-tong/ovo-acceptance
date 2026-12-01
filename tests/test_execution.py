#!/usr/bin/env python3
"""S-04: platform execution capability selection and permission boundary."""
import unittest

from ovo_content import execution


class PlatformExecutionTest(unittest.TestCase):
    def test_official_api_is_preferred_over_host_and_browser(self):
        profiles = [
            execution.profile("browser", "browser_attested", "x", ["search", "read"]),
            execution.profile("host", "host_connector", "x", ["search", "read", "publish"]),
            execution.profile("api", "official_api", "x", ["search", "read", "publish"]),
        ]
        got = execution.select(profiles, ["search", "publish"])
        self.assertEqual("api", got["selected"]["adapter_id"])
        self.assertEqual(["host"], [row["adapter_id"] for row in got["fallbacks"]])
        self.assertEqual([], got["missing"])

    def test_missing_capability_is_explicit(self):
        profiles = [execution.profile("api", "official_api", "x", ["search"])]
        got = execution.select(profiles, ["reply"])
        self.assertIsNone(got["selected"])
        self.assertEqual(["reply"], got["missing"])

    def test_unknown_kind_or_capability_is_refused(self):
        with self.assertRaises(ValueError):
            execution.profile("x", "magic", "x", ["search"])
        with self.assertRaises(ValueError):
            execution.profile("x", "official_api", "x", ["teleport"])
        with self.assertRaises(ValueError):
            execution.select([], ["teleport"])


class ProductRankTest(unittest.TestCase):
    """产品用实测证据给的 rank 优先于家族默认偏好；家族层不替产品判定谁能跑。"""

    def test_product_rank_beats_family_preference(self):
        profiles = [
            execution.profile("api", "official_api", "x", ["publish"], rank=2),
            execution.profile("attach", "browser_attested", "x", ["publish"], rank=0),
            execution.profile("cdp", "browser_attested", "x", ["publish"], rank=1),
        ]
        got = execution.select(profiles, ["publish"])
        self.assertEqual("attach", got["selected"]["adapter_id"])
        self.assertEqual(["cdp", "api"], [row["adapter_id"] for row in got["fallbacks"]])
        self.assertEqual("product-ranked", got["ordering"])

    def test_family_preference_applies_only_without_rank(self):
        profiles = [execution.profile("browser", "browser_attested", "x", ["publish"]),
                    execution.profile("api", "official_api", "x", ["publish"])]
        got = execution.select(profiles, ["publish"])
        self.assertEqual("api", got["selected"]["adapter_id"])
        self.assertEqual("family-default", got["ordering"])

    def test_ranked_adapters_come_before_unranked_ones(self):
        # 只有部分适配器带 rank 时，带 rank 的按产品顺序排在前面，
        # 其余仍按家族偏好排——不把「没 rank」当成 rank 0。
        profiles = [
            execution.profile("api", "official_api", "x", ["publish"]),
            execution.profile("attach", "browser_attested", "x", ["publish"], rank=5),
        ]
        got = execution.select(profiles, ["publish"])
        self.assertEqual("attach", got["selected"]["adapter_id"])
        self.assertEqual(["api"], [row["adapter_id"] for row in got["fallbacks"]])

    def test_rank_is_absent_unless_a_product_gives_one(self):
        plain = execution.profile("api", "official_api", "x", ["search"])
        self.assertNotIn("rank", plain)

    def test_execution_skips_candidates_that_are_not_installed_or_authorized(self):
        profiles = [
            execution.profile("ranked", "official_api", "x", ["publish"], rank=0,
                              installed=False, authorized=True, platform_allowed=True,
                              healthy=True, receipt_reliable=True),
            execution.profile("working", "browser_attested", "x", ["publish"], rank=1,
                              installed=True, authorized=True, platform_allowed=True,
                              healthy=True, receipt_reliable=True),
        ]
        planned = execution.select(profiles, ["publish"])
        self.assertEqual("ranked", planned["selected"]["adapter_id"])
        self.assertEqual([], planned["executable"])
        got = execution.select(profiles, ["publish"], execute=True)
        self.assertEqual("working", got["selected"]["adapter_id"])
        self.assertEqual(["working"], [row["adapter_id"] for row in got["executable"]])
        self.assertEqual("not_installed", got["unavailable"][0]["reasons"][0])

    def test_execution_refuses_unknown_health_and_receipts(self):
        row = execution.profile("api", "official_api", "x", ["publish"],
                                installed=True, authorized=True, platform_allowed=True)
        got = execution.select([row], ["publish"], execute=True)
        self.assertIsNone(got["selected"])
        self.assertEqual(["publish"], got["missing"])
        reasons = got["unavailable"][0]["reasons"]
        self.assertIn("health_unknown", reasons)
        self.assertIn("receipt_reliability_unknown", reasons)

    def test_selection_counts_every_declared_adapter(self):
        profiles = [execution.profile("api", "official_api", "x", ["search"]),
                    execution.profile("browser", "browser_attested", "x", ["publish"])]
        got = execution.select(profiles, ["search"])
        self.assertEqual(2, got["considered"])  # 不能执行的也计入声明总数
        self.assertEqual("api", got["selected"]["adapter_id"])


if __name__ == "__main__":
    unittest.main()
