"""证据边界只能作为文末风险提示，不能变成正文主线。"""
from __future__ import annotations

import unittest

from ovo_content import boundary, deck


COMPACT = """# 业务方案

## 0. 结论

先做设备无关的质检工作流，再验证专业双目硬件。

## 1. 场景

高价值镜头进入拍摄后，返工和清理成本不可预测。

## 2. 下一步

用同角色、同任务的项目做一次可拒绝的付费试点。

## 证据边界

- 20 条链中 0 条完成商业验证；未验证方向只作为研究假设，不写成产品承诺。
- 记录数不是用户数，TAM 不是订单，BOM 不是售价，样机指标不是客户验收。
- 各链停止条件见第 9 节；完整检查：未运行。
"""


SCATTERED = """# 业务方案

> 读法：每个判断都标注依据强度；未验证不等于没有需求。

## 0. 结论

当前判断：证据不足。现有证据能支持什么：只能作为假设。

## 1. 场景

商业环节仍处于假设状态，未完成验证；缺少合格的商业证据。

## 2. 用户

当前没有绑定任何证据，只能把这条链当作待验证的产品假设。

## 3. 商业

结论强度：假设（待验证）；这些记录不证明成交、定价、市场规模或因果。

## 边界

本方案不证明总体比例、市场规模或因果。
"""


class ReportBoundaryTests(unittest.TestCase):
    def test_compact_final_block_passes(self):
        result = boundary.audit_text(COMPACT)
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual("PASS", result["verdict"])
        self.assertEqual("## 证据边界", result["block"]["heading"])

    def test_scattered_caveats_are_flagged(self):
        result = boundary.audit_text(SCATTERED)
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("boundary_scattered", codes)

    def test_block_at_the_top_is_too_early(self):
        text = "# 业务方案\n\n## 证据边界\n\n- 这只是假设。\n\n" + "\n\n".join(
            "## 第 %d 节\n\n结论与下一步。" % index for index in range(1, 20)
        )
        result = boundary.audit_text(text)
        self.assertIn("boundary_too_early",
                      {item["code"] for item in result["findings"]})
        self.assertFalse(result["ok"])

    def test_block_over_five_lines_is_an_error(self):
        text = COMPACT.replace(
            "- 各链停止条件见第 9 节；完整检查：未运行。",
            "- 各链停止条件见第 9 节；完整检查：未运行。\n"
            "- 补充说明一。\n- 补充说明二。\n- 补充说明三。")
        result = boundary.audit_text(text)
        self.assertIn("boundary_block_too_long",
                      {item["code"] for item in result["findings"]})
        self.assertFalse(result["ok"])


def page(index: int, **overrides):
    body = {
        "index": index,
        "role": "argument",
        "title": "判断",
        "claim": "这一页要让读者带走一句判断",
        "text_chars": 180,
        "notes": "讲这一页",
    }
    body.update(overrides)
    return body


class DeckBoundaryTests(unittest.TestCase):
    def test_boundary_page_at_the_end_passes(self):
        result = deck.review({
            "schema": deck.SCHEMA,
            "canvas": {"width": 1600, "height": 900},
            "pages": [
                page(1, role="cover", title="封面"),
                page(2, title="结论", claim="先做诊断工作流"),
                page(3, title="下一步", claim="做一次付费试点"),
                page(4, title="证据边界", role="appendix", boundary=True,
                     claim="未验证方向不写成产品承诺", text_chars=120),
            ],
        })
        self.assertFalse([item for item in result["findings"]
                          if item["code"].startswith("boundary_")])

    def test_boundary_page_in_the_body_is_an_error(self):
        result = deck.review({
            "schema": deck.SCHEMA,
            "canvas": {"width": 1600, "height": 900},
            "pages": [
                page(1, role="cover", title="封面"),
                page(2, title="证据边界", role="appendix", boundary=True,
                     claim="未验证方向不写成产品承诺", text_chars=120),
                page(3, title="结论", claim="先做诊断工作流"),
                page(4, title="下一步", claim="做一次付费试点"),
                page(5, title="交付", claim="成稿与证据附录"),
            ],
        })
        self.assertIn("boundary_too_early",
                      {item["code"] for item in result["findings"]})

    def test_two_boundary_pages_are_overuse(self):
        result = deck.review({
            "schema": deck.SCHEMA,
            "canvas": {"width": 1600, "height": 900},
            "pages": [
                page(1, title="证据边界", role="appendix", boundary=True),
                page(2, title="结论", claim="先做诊断工作流"),
                page(3, title="证据边界", role="appendix", boundary=True),
            ],
        })
        self.assertIn("boundary_overuse",
                      {item["code"] for item in result["findings"]})


if __name__ == "__main__":
    unittest.main()
