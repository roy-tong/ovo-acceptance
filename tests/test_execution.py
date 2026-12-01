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


if __name__ == "__main__":
    unittest.main()
