"""The public bundle examples must keep the outcomes the README promises."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(example):
    return subprocess.run(
        [sys.executable, "-m", "ovo_acceptance", "bundle", str(ROOT / "examples" / example)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


class BundleExamplesTest(unittest.TestCase):
    def test_valid_bundle_passes(self):
        result = run("valid-bundle.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_unproven_bundle_is_blocked(self):
        result = run("unproven-bundle.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("BLOCKED", result.stdout)
        self.assertIn("UNPROVEN", result.stdout)


if __name__ == "__main__":
    unittest.main()
