import unittest
from pathlib import Path

import ovo_acceptance
import ovo_content

ROOT = Path(__file__).resolve().parents[1]


class UmbrellaPackagingTest(unittest.TestCase):
    def test_distribution_is_named_ovo_lab(self):
        setup = (ROOT / "setup.py").read_text(encoding="utf-8")
        self.assertIn('name="ovo-lab"', setup)
        self.assertIn('version="0.4.1"', setup)
        self.assertIn("ovo_content", setup)

    def test_both_packages_are_importable(self):
        self.assertEqual("0.4.1", ovo_acceptance.__version__)
        self.assertEqual("0.1.0", ovo_content.__version__)
        self.assertTrue(hasattr(ovo_content, "load_pack"))
        self.assertTrue(hasattr(ovo_content, "compile_policy"))

    def test_manifest_includes_knowledge(self):
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        self.assertIn("recursive-include knowledge *.json", manifest)


if __name__ == "__main__":
    unittest.main()
