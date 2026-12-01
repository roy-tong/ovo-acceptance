#!/usr/bin/env python3
"""E-03: capability usage is operational telemetry, not a business result."""
import tempfile
import unittest
from pathlib import Path

from ovo_acceptance import capability_usage


class CapabilityUsageTest(unittest.TestCase):
    def test_record_and_summarize_keep_failures_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.jsonl"
            capability_usage.record(path, capability="search", product="askovo")
            capability_usage.record(path, capability="search", product="askovo",
                                    status="failed", detail="timeout")
            capability_usage.record(path, capability="deck", product="folovo",
                                    status="fallback", fallback="structural-draft")
            summary = capability_usage.summarize(path)
        self.assertEqual("ovo.capability-usage-summary/1", summary["schema"])
        self.assertEqual(3, summary["total"])
        self.assertEqual(2, summary["by_status"]["failed"] + summary["by_status"]["ok"])
        self.assertEqual(1, summary["fallbacks"])
        self.assertEqual(2, summary["by_capability"]["search"])

    def test_malformed_lines_are_skipped_and_missing_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.jsonl"
            path.write_text("{not json}\n", encoding="utf-8")
            summary = capability_usage.summarize(path)
            empty = capability_usage.summarize(Path(tmp) / "missing.jsonl")
        self.assertEqual(0, summary["total"])
        self.assertEqual(0, empty["total"])
        with self.assertRaises(ValueError):
            capability_usage.record(path, capability="x", product="y", status="magic")


if __name__ == "__main__":
    unittest.main()
