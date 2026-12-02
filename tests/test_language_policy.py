"""业务语言检查：谁做什么、结果是什么，而不是技术词和空话。"""
from __future__ import annotations

import unittest

from ovo_content import deck, language


CLEAN = """# 业务方案

## 先做哪一段

客服每天处理 300 张工单。系统先读店铺政策和订单，生成回复草稿；客服审核后发送。

## 怎么验证

下个月选 6 家店，记录草稿通过率、解决时长和续费。

## 证据边界

- 这只说明草稿能不能用，不证明解决更快或客户愿意续费。
"""


DIRTY = """# 市场分析

我们基于多源数据，通过智能引擎实现客服能力的全面提升，打造行业标杆。

对于一线客服而言，在响应效率方面进行了优化，得到了显著提升。

这套闭环方案将赋能企业，构建护城河，实现端到端覆盖。
"""


class ReportLanguageTest(unittest.TestCase):
    def test_clean_business_text_passes(self):
        result = language.audit_text(CLEAN)
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual("PASS", result["verdict"])

    def test_ai_filler_and_translationese_are_flagged(self):
        result = language.audit_text(DIRTY)
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("ai_filler", codes)
        self.assertIn("translationese", codes)
        self.assertIn("slogan", codes)

    def test_english_marketing_filler_is_flagged(self):
        text = "# Plan\n\nWe will leverage a seamless platform to empower teams and unlock growth.\n"
        result = language.audit_text(text)
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("ai_filler", codes)

    def test_internal_terms_are_errors_in_the_body(self):
        text = "# 方案\n\n这条链的 context_key 是 ctx-1，状态为 needs-validation。\n"
        result = language.audit_text(text)
        self.assertFalse(result["ok"])
        self.assertIn("engine_vocabulary",
                      {item["code"] for item in result["findings"]})

    def test_appendix_may_keep_method_vocabulary(self):
        text = "# 方案\n\n先做客服草稿，再由客服审核发送。\n\n## 附录：方法档案\n\ncontext_key: ctx-1；E2 记录 3 条。\n"
        result = language.audit_text(text)
        self.assertTrue(result["ok"], result["findings"])

    def test_technical_profile_skips_internal_terms(self):
        text = "# 方法\n\ncontext_key 与 E2 只用于研究档案。\n"
        result = language.audit_text(text, profile="technical")
        self.assertTrue(result["ok"], result["findings"])


def page(index: int, **overrides):
    body = {
        "index": index,
        "role": "argument",
        "title": "客服无需修改就通过了 38% 的草稿",
        "claim": "6 家店用了 4 周，共 1,200 张工单",
        "text_chars": 160,
        "notes": "讲这一页",
    }
    body.update(overrides)
    return body


class DeckLanguageTest(unittest.TestCase):
    def test_topic_title_is_flagged(self):
        findings = language.review_pages([page(1, title="市场分析")])
        self.assertIn("title_is_topic", {item["code"] for item in findings})

    def test_assertion_title_passes(self):
        findings = language.review_pages([page(1)])
        self.assertFalse(findings, findings)

    def test_engine_vocabulary_in_a_page_is_an_error(self):
        findings = language.review_pages([page(1, claim="状态为 needs-validation")])
        self.assertIn("page_engine_vocabulary",
                      {item["code"] for item in findings})

    def test_deck_review_includes_language_findings(self):
        result = deck.review({
            "schema": deck.SCHEMA,
            "canvas": {"width": 1600, "height": 900},
            "pages": [page(1, title="市场分析", claim="赋能客服，打造闭环")],
        })
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("title_is_topic", codes)
        self.assertIn("page_ai_filler", codes)


if __name__ == "__main__":
    unittest.main()


class PageBodyLanguageTest(unittest.TestCase):
    def test_page_body_internal_terms_are_errors(self):
        findings = language.review_pages([{
            "index": 2, "role": "argument", "title": "市场",
            "text": "这条链路写入 evidence.jsonl，状态是 PASS_WITH_GAP。",
        }])
        self.assertTrue([row for row in findings
                         if row["code"] == "page_engine_vocabulary" and row["severity"] == "error"])

    def test_page_body_ai_filler_is_a_warning(self):
        findings = language.review_pages([{
            "index": 3, "role": "argument", "title": "方案",
            "text": "我们打造一站式平台，赋能客户，构建护城河，实现端到端覆盖。",
        }])
        self.assertTrue([row for row in findings
                         if row["code"] == "page_ai_filler" and row["severity"] == "warning"])
