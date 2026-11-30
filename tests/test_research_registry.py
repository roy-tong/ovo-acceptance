import unittest

from ovo_content import research


class ResearchRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = research.load_registry()

    def test_registry_is_valid_and_askovo_owned(self):
        self.assertEqual([], research.validate_registry(self.doc))
        self.assertEqual("askovo", self.doc["owner"])
        self.assertIn("folovo", self.doc["contributors"])
        self.assertIn("growovo", self.doc["contributors"])

    def test_registry_has_the_expected_first_slice(self):
        self.assertEqual(35, len(self.doc["sources"]))
        self.assertEqual(24, len(research.coverage(self.doc, "askovo")))
        self.assertEqual(6, len(research.coverage(self.doc, "folovo")))
        self.assertEqual(5, len(research.coverage(self.doc, "growovo")))

    def test_blocked_entries_stay_negative(self):
        blocked = [source for source in self.doc["sources"] if source["status"] == "blocked"]
        self.assertGreater(len(blocked), 0)
        for source in blocked:
            self.assertIn("do not enable", source["notes"])
            self.assertNotIn("supported", source["notes"].lower())

    def test_every_source_has_terms_bias_and_refs(self):
        for source in self.doc["sources"]:
            self.assertTrue(source["license_terms"].strip(), source["source_id"])
            self.assertTrue(source["bias"].strip(), source["source_id"])
            self.assertTrue(source["source_refs"], source["source_id"])
            self.assertTrue(source["product_refs"], source["source_id"])

    def test_source_ids_are_unique(self):
        ids = research.source_ids(self.doc)
        self.assertEqual(len(ids), len(set(ids)))

    def test_digest_is_stable(self):
        self.assertEqual(research.digest(self.doc), research.digest(research.load_registry()))
        self.assertTrue(research.digest(self.doc).startswith("sha256:"))


if __name__ == "__main__":
    unittest.main()
