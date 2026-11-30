import unittest

from ovo_content import platforms, policy, schema
from ovo_content.contracts import EFFECTIVE_CONTENT_POLICY_SCHEMA, PLATFORM_RULE_SCHEMA


def request(**overrides):
    payload = {
        "platform": "xiaohongshu",
        "artifact_type": "social_post",
        "intent": "product_adoption",
        "language": "zh-CN",
        "audience": "独立开发者",
        "requirements": {"cta": "查看仓库", "marketing": True},
    }
    payload.update(overrides)
    return payload


def profile():
    return {
        "schema": "ovo.voice-profile/1",
        "profile_id": "demo-user",
        "schema_version": 1,
        "revision": 1,
        "languages": ["zh-CN"],
        "preferences": {"directness": "high"},
        "registers": {"product_adoption": {"narrative": "preferred"}},
        "feedback": {"confirmed": [], "inferred": [], "accepted_examples": [], "rejected_examples": []},
    }


def tiny_pack(rules):
    return {"registry": {"schema": "ovo.platform-pack/1"}, "platforms": {
        "xiaohongshu": {"entry": {"platform": "xiaohongshu"}, "rules": rules, "sources": []}}}


def rule(**overrides):
    payload = {
        "schema": PLATFORM_RULE_SCHEMA,
        "rule_id": "demo.xiaohongshu.hard.contact",
        "platform": "xiaohongshu",
        "artifact_type": "any",
        "intent": [],
        "scope": "content",
        "kind": "hard",
        "value": {"forbidden": True},
        "source_refs": ["demo:source"],
        "evidence_status": "official",
        "overridable": False,
        "official_limit": False,
        "valid_from": "2026-11-22",
        "review_after": "2027-02-28",
        "conflicts": [],
        "origin": "family",
    }
    payload.update(overrides)
    return payload


class PolicyResolverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = platforms.load_pack()

    def test_marketing_request_applies_business_voice_and_official_rules(self):
        record = policy.compile_policy(request(), self.pack, profile=profile(),
                                       business={"cta_required": True, "disclosure_required": True})
        self.assertEqual([], schema.validate(record, EFFECTIVE_CONTENT_POLICY_SCHEMA))
        applied = {item["rule_id"] for item in record["applied"]}
        self.assertIn("growovo.xiaohongshu.gate.contact_info", applied)
        self.assertIn("business.cta_required", applied)
        self.assertIn("voice.directness", applied)
        self.assertIn("voice.narrative", applied)
        self.assertNotIn("folovo.xiaohongshu.limit.body", applied)

    def test_non_marketing_request_overrides_cta(self):
        record = policy.compile_policy(
            request(requirements={"marketing": False, "cta": ""}), self.pack,
            business={"cta_required": True})
        applied = {item["rule_id"] for item in record["applied"]}
        overridden = {item["rule_id"] for item in record["overridden"]}
        self.assertNotIn("business.cta_required", applied)
        self.assertIn("business.cta_required", overridden)
        self.assertEqual("user_request", next(item["by"] for item in record["overridden"]
                                              if item["rule_id"] == "business.cta_required"))

    def test_hard_rule_cannot_be_overridden(self):
        pack = tiny_pack([rule()])
        record = policy.compile_policy(
            request(overrides={"demo.xiaohongshu.hard.contact": {"reason": "test"}}), pack)
        applied = {item["rule_id"] for item in record["applied"]}
        unresolved = {item["rule_id"] for item in record["unresolved"]}
        self.assertNotIn("demo.xiaohongshu.hard.contact", applied)
        self.assertIn("demo.xiaohongshu.hard.contact", unresolved)
        self.assertEqual("owner_decision", next(item["needs"] for item in record["unresolved"]))

    def test_growth_heuristic_is_dropped_unless_requested(self):
        growth = rule(rule_id="demo.xiaohongshu.growth.cadence",
                      kind="growth_heuristic", value={"per_week": 3},
                      source_refs=["demo:source"], overridable=True)
        pack = tiny_pack([growth])
        dropped = policy.compile_policy(request(), pack)
        self.assertIn("demo.xiaohongshu.growth.cadence",
                      {item["rule_id"] for item in dropped["dropped"]})
        applied = policy.compile_policy(request(allow_growth_heuristics=True), pack)
        self.assertIn("demo.xiaohongshu.growth.cadence",
                      {item["rule_id"] for item in applied["applied"]})

    def test_policy_digest_is_stable_for_same_request(self):
        first = policy.compile_policy(request(), self.pack)
        second = policy.compile_policy(request(), self.pack)
        self.assertEqual(first["digest"], second["digest"])
        self.assertTrue(first["digest"].startswith("sha256:"))

    def test_editorial_intent_selects_folovo_default(self):
        record = policy.compile_policy(request(intent="editorial_insight"), self.pack)
        applied = {item["rule_id"] for item in record["applied"]}
        self.assertIn("folovo.xiaohongshu.limit.body", applied)
        self.assertIn("growovo.xiaohongshu.limit.body", applied)


if __name__ == "__main__":
    unittest.main()
