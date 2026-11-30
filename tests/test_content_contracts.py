import json
import unittest
from pathlib import Path

from ovo_content import artifacts, contracts, schema
from ovo_content.contracts import (CONTENT_ARTIFACT_SCHEMA, EFFECTIVE_CONTENT_POLICY_SCHEMA,
                                   PLATFORM_PACK_SCHEMA, PLATFORM_RULE_SCHEMA,
                                   SOURCE_REGISTRY_SCHEMA, VOICE_PROFILE_SCHEMA)

ROOT = Path(__file__).resolve().parents[1]


def rule(**overrides):
    payload = {
        "schema": PLATFORM_RULE_SCHEMA,
        "rule_id": "demo.x.limit.body",
        "platform": "x",
        "artifact_type": "any",
        "intent": [],
        "scope": "content",
        "kind": "editorial_default",
        "value": {"min": 1, "max": 280},
        "statement": "demo",
        "action": "",
        "source_refs": ["demo:source"],
        "evidence_status": "pending_revalidation",
        "overridable": True,
        "official_limit": False,
        "valid_from": "2026-11-22",
        "review_after": "2027-02-28",
        "conflicts": [],
        "origin": "family",
    }
    payload.update(overrides)
    return payload


class ContractRegistryTest(unittest.TestCase):
    def test_every_content_contract_is_registered(self):
        registry = json.loads((ROOT / "contracts/family-schemas.json").read_text(encoding="utf-8"))
        for uri, filename in contracts.SCHEMA_FILES.items():
            self.assertEqual("schema", registry["schemas"][uri]["status"], uri)
            self.assertEqual(filename, registry["schemas"][uri]["contract"], uri)

    def test_platform_rule_accepts_a_valid_record(self):
        self.assertEqual([], schema.validate(rule(), PLATFORM_RULE_SCHEMA))

    def test_platform_rule_rejects_unknown_kind(self):
        errors = schema.validate(rule(kind="vibes"), PLATFORM_RULE_SCHEMA)
        self.assertTrue(errors)
        self.assertEqual("ENUM", errors[0]["code"])

    def test_voice_profile_rejects_missing_feedback(self):
        profile = {
            "schema": VOICE_PROFILE_SCHEMA,
            "profile_id": "demo-user",
            "schema_version": 1,
            "revision": 1,
            "languages": ["zh-CN"],
            "preferences": {},
            "registers": {},
        }
        errors = schema.validate(profile, VOICE_PROFILE_SCHEMA)
        self.assertTrue(any(item["code"] == "REQUIRED" for item in errors))

    def test_artifact_rejects_published_draft(self):
        doc = {
            "schema": CONTENT_ARTIFACT_SCHEMA,
            "artifact_id": "content-001",
            "artifact_type": "social_post",
            "platform": "xiaohongshu",
            "language": "zh-CN",
            "content": "demo",
            "provenance": {
                "content_engine_version": "0.1.0",
                "platform_pack_digest": "sha256:" + "a" * 64,
                "prompt_recipe_version": "1.0.0",
                "source_digest": "sha256:" + "b" * 64,
            },
            "checks": [],
            "status": "draft_ready",
            "delivery_state": "published",
        }
        errors = artifacts.validate_artifact(doc)
        self.assertTrue(any("published" in item for item in errors))

    def test_policy_schema_is_registered_and_loadable(self):
        self.assertTrue(schema.load_schema(EFFECTIVE_CONTENT_POLICY_SCHEMA)["properties"])
        self.assertTrue(schema.load_schema(PLATFORM_PACK_SCHEMA)["properties"])
        self.assertTrue(schema.load_schema(SOURCE_REGISTRY_SCHEMA)["properties"])


if __name__ == "__main__":
    unittest.main()
