#!/usr/bin/env python3
"""S-02: discover My Voice modules without loading the whole skill."""
import tempfile
import unittest
from pathlib import Path

from ovo_content import voice_modules


class VoiceModuleDiscoveryTest(unittest.TestCase):
    def test_four_modules_are_discovered_from_a_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "references").mkdir()
            (home / "references" / "voice-profile.md").write_text("x", encoding="utf-8")
            (home / "SKILL.md").write_text("x", encoding="utf-8")
            (home / "design").mkdir()
            (home / "design" / "theme.md").write_text("x", encoding="utf-8")
            (home / "registry").mkdir()
            (home / "registry" / "render_deck.py").write_text("x", encoding="utf-8")
            got = voice_modules.discover(home)
        self.assertEqual("ovo.voice-capabilities/1", got["schema"])
        self.assertEqual([], got["missing"])
        self.assertTrue(all(got["available"].values()))
        self.assertIn("不复制凭据", got["boundary"])

    def test_partial_home_reports_missing_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "registry").mkdir()
            (home / "registry" / "render_deck.py").write_text("x", encoding="utf-8")
            got = voice_modules.discover(home)
        self.assertTrue(got["available"]["document_renderer"])
        self.assertIn("voice_profile", got["missing"])
        self.assertIn("writing_engine", got["missing"])


if __name__ == "__main__":
    unittest.main()
