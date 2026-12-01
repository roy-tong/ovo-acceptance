import re
import unittest
from pathlib import Path

import ovo_acceptance
import ovo_content

ROOT = Path(__file__).resolve().parents[1]


class UmbrellaPackagingTest(unittest.TestCase):
    def test_distribution_is_named_ovo_lab(self):
        setup = (ROOT / "setup.py").read_text(encoding="utf-8")
        self.assertIn('name="ovo-lab"', setup)
        self.assertIn("ovo_content", setup)

    def test_package_version_matches_the_metadata(self):
        # Read back rather than restated: the risk is drift between `setup.py`
        # and `__version__`, not the number itself, and restating it here means
        # a bump has to be typed three times.
        setup = (ROOT / "setup.py").read_text(encoding="utf-8")
        declared = re.search(r'version="(\d[^"]*)"', setup)
        self.assertIsNotNone(declared, "setup.py must declare a version")
        self.assertEqual(declared.group(1), ovo_acceptance.__version__)

    def test_both_packages_are_importable(self):
        self.assertRegex(ovo_content.__version__, r"^\d+\.\d+\.\d+$")
        self.assertTrue(hasattr(ovo_content, "load_pack"))
        self.assertTrue(hasattr(ovo_content, "compile_policy"))

    def test_manifest_includes_knowledge(self):
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        self.assertIn("recursive-include knowledge *.json", manifest)


if __name__ == "__main__":
    unittest.main()
