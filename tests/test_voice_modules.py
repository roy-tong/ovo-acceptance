#!/usr/bin/env python3
"""S-02: discover My Voice modules without loading the whole skill."""
import tempfile
import unittest
import json
from pathlib import Path

from ovo_content import voice_modules


class VoiceModuleDiscoveryTest(unittest.TestCase):
    def test_manifest_declares_independent_versioned_modules_and_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            manifest = {"schema": "my-voice.modules/1", "version": "3.0.0", "modules": {}}
            for name in voice_modules.MODULES:
                module_dir = home / "modules" / name
                module_dir.mkdir(parents=True)
                (module_dir / "SKILL.md").write_text(name, encoding="utf-8")
                manifest["modules"][name] = {
                    "version": "1.0.0", "entry": "modules/%s/SKILL.md" % name,
                    "inputs": ["task"], "outputs": ["result"],
                }
            (home / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            got = voice_modules.discover(home)
            loaded = voice_modules.load_module("creative_direction", home=home)
        self.assertEqual([], got["missing"])
        self.assertEqual("3.0.0", got["version"])
        self.assertEqual("1.0.0", got["modules"]["creative_direction"]["version"])
        self.assertEqual("creative_direction", loaded.strip())

    def test_manifest_is_required_instead_of_guessing_from_filenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "references").mkdir()
            (home / "references" / "voice-creative-design.md").write_text("x", encoding="utf-8")
            got = voice_modules.discover(home)
        self.assertEqual(list(voice_modules.MODULES), got["missing"])
        self.assertIn("manifest", got["reason"])


if __name__ == "__main__":
    unittest.main()
