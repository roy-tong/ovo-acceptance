#!/usr/bin/env python3
"""S-01: one acquisition record and the shared source-registry check."""
import json
import unittest
from pathlib import Path

from ovo_content import acquisition

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "knowledge" / "research" / "registry.json"


class AcquisitionContractTest(unittest.TestCase):
    def test_record_requires_access_basis_and_hashes_content(self):
        row = acquisition.record(
            adapter="reddit-json", source="reddit", url="https://reddit.com/r/x/1",
            fetched_at="2026-12-01T00:00:00Z", content="hello",
            access_basis="official_api")
        self.assertEqual("ovo.acquisition-record/1", row["schema"])
        self.assertTrue(row["content_hash"].startswith("sha256:"))
        self.assertEqual("official_api", row["access_basis"])
        with self.assertRaises(ValueError):
            acquisition.record(adapter="a", source="b", url="c", fetched_at="d",
                               content="e", access_basis="")

    def test_real_registry_validates_and_blocked_stays_disabled(self):
        document = json.loads(REGISTRY.read_text(encoding="utf-8"))
        got = acquisition.validate_registry(document)
        self.assertEqual(35, got["sources"])
        self.assertGreaterEqual(got["blocked"], 1)
        blocked = next(row for row in document["sources"] if row["status"] == "blocked")
        blocked["enabled"] = True
        with self.assertRaises(ValueError):
            acquisition.validate_registry(document)

    def test_duplicate_or_incomplete_sources_are_refused(self):
        with self.assertRaises(ValueError):
            acquisition.validate_registry({"sources": [
                {"source_id": "a", "status": "supported", "access_modes": ["api"],
                 "product_refs": ["askovo"]},
                {"source_id": "a", "status": "supported", "access_modes": ["api"],
                 "product_refs": ["askovo"]},
            ]})
        with self.assertRaises(ValueError):
            acquisition.validate_registry({"sources": [
                {"source_id": "b", "status": "supported", "access_modes": [],
                 "product_refs": ["askovo"]},
            ]})


if __name__ == "__main__":
    unittest.main()
