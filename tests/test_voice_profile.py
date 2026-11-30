import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ovo_content import voice
from ovo_content.contracts import VOICE_PROFILE_SCHEMA


def profile(**overrides):
    payload = {
        "schema": VOICE_PROFILE_SCHEMA,
        "profile_id": "demo-user",
        "schema_version": 1,
        "revision": 1,
        "languages": ["zh-CN", "en"],
        "preferences": {"directness": "high", "translationese": "avoid"},
        "registers": {"social": {"narrative": "preferred"}},
        "feedback": {"confirmed": [], "inferred": [], "accepted_examples": [], "rejected_examples": []},
    }
    payload.update(overrides)
    return payload


class VoiceProfileTest(unittest.TestCase):
    def test_valid_profile(self):
        self.assertEqual([], voice.validate_profile(profile()))

    def test_profile_id_must_be_opaque_and_path_safe(self):
        errors = voice.validate_profile(profile(profile_id="roy/../../etc"))
        self.assertTrue(any("profile_id" in item for item in errors))

    def test_schema_version_two_is_rejected(self):
        errors = voice.validate_profile(profile(schema_version=2))
        self.assertTrue(errors)

    def test_digest_is_deterministic(self):
        first = voice.profile_digest(profile())
        second = voice.profile_digest(profile())
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("sha256:"))

    def test_local_profile_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            with mock.patch.dict(os.environ, {"OVO_PROFILE_HOME": temporary}):
                target = voice.local_profile_dir("demo-user") / "voice.json"
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(profile(), ensure_ascii=False), encoding="utf-8")
                loaded = voice.load_local_profile("demo-user")
                self.assertEqual("demo-user", loaded["profile_id"])
                self.assertTrue(str(target).startswith(temporary))

    def test_local_profile_rejects_path_traversal(self):
        with self.assertRaises(voice.VoiceError):
            voice.local_profile_dir("../other")


if __name__ == "__main__":
    unittest.main()
