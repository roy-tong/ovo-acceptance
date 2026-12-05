"""`ovo.deck-review/1` 的规则复刻真实失败现场，而不是抽象规则。

四个案例来自 2026-12-02 的两场真实会话：

* FACE.AI 汇报稿：p3 标题写「7 个产品资产」，页面只排了 V1–V3 三个；
* 同一份稿：一页米色、一页黑色交替，用户反馈「切换的时候眼睛不舒服」；
* 同一份稿：正文 12px，用户反馈「字太小了，看不清」；
* 同一份稿：舞台只做了 ``scale()``，漏了 ``translate(-50%,-50%)``，
  整页掉到画面右下角。

外加 Codex 做 BP 时的反馈：「核心信息被阉割」→ 必覆盖要点无人承接；
「主线不清晰」→ 主线小节缺判断或无对应页面。
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from ovo_content import deck
from ovo_content.contracts import SCHEMA_FILES

ROOT = Path(__file__).resolve().parents[1]


def page(index: int, **overrides):
    body = {
        "index": index,
        "section": "S1",
        "role": "argument",
        "theme": "light",
        "component": "argument.split",
        "title": "判断",
        "claim": "这一页要让读者带走一句判断",
        "items": 3,
        "text_chars": 180,
        "notes": "讲这一页",
        "covers": ["A1"],
        "label": str(index),
        "blocks": [{"role": "text", "text": "正文", "font": 20,
                    "rect": {"x": 0.06, "y": 0.12, "w": 0.86, "h": 0.72}}],
    }
    body.update(overrides)
    return body


def document(**overrides):
    body = {
        "schema": deck.SCHEMA,
        "canvas": {"width": 1600, "height": 900},
        "type_scale": {"body": 20, "title": 44},
        "anchors": [{"id": "A1", "text": "企业开始按结果采购专业劳动", "must_cover": True}],
        "spine": [{"section": "S1", "takeaway": "采购标准从工具转向结果", "pages": [1, 2, 3]}],
        "pages": [
            page(1, role="cover", component="brand.cover", text_chars=60, covers=["A1"]),
            page(2),
            page(3),
        ],
    }
    body.update(overrides)
    return body


class DocumentContractTest(unittest.TestCase):
    def test_deck_review_is_registered_as_a_module_kind(self):
        registry = json.loads((ROOT / "contracts" / "family-schemas.json").read_text(encoding="utf-8"))
        entry = registry["schemas"][deck.SCHEMA]
        self.assertEqual("module", entry["status"])
        self.assertEqual("ovo_content/deck.py", entry["module"])
        self.assertTrue((ROOT / entry["module"]).is_file())
        self.assertNotIn(deck.SCHEMA, SCHEMA_FILES)

    def test_rejects_unknown_role_and_duplicate_pages(self):
        errors = deck.validate_document(document(pages=[page(1, role="vibes"), page(1)]))
        self.assertTrue(any("role" in error for error in errors), errors)
        self.assertTrue(any("duplicated" in error for error in errors), errors)

    def test_a_deck_without_findings_passes(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover", text_chars=60,
                 title="企业开始按结果采购专业劳动",
                 claim="三个行业把验收标准写成了结果"),
            page(2, title="采购标准已经从工具转向结果",
                 claim="三家客户把付款条件改成按交付结果结算"),
            page(3, title="先做一次付费试点，再谈年度合同",
                 claim="付费试点能在四周内暴露交付缺口"),
        ]))
        self.assertEqual([], result["findings"])
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual("PASS", result["verdict"])

    def test_a_deck_with_remarks_passes_with_gap(self):
        """有提示、但每一条都测到了：PASS_WITH_GAP。

        `document()` 这份「基本稿」带 3 条提示（两页标题只有主题词、两页论点
        重复）。以前它报 PASS——同一份 deck 里的 `title_is_topic` 在 language
        检查下算 warning，汇总判决却算通过，于是「标题只有主题词」的稿子一路
        绿灯。判决词统一之后，有提示就是 PASS_WITH_GAP，`ok` 仍为真。
        """
        result = deck.review(document())
        self.assertEqual(3, result["counts"]["warning"], result["findings"])
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual("PASS_WITH_GAP", result["verdict"])


class ClaimCountTest(unittest.TestCase):
    def test_reads_chinese_and_arabic_counts(self):
        self.assertEqual(7, deck.claim_count("7 个产品资产")[0])
        self.assertEqual(4, deck.claim_count("四个阶段，四条闭环")[0])
        self.assertEqual(12, deck.claim_count("12 项测试矩阵")[0])

    def test_ignores_ranges_and_single_units(self):
        self.assertIsNone(deck.claim_count("3–5 个视觉参考"))
        self.assertIsNone(deck.claim_count("一个问题"))
        self.assertIsNone(deck.claim_count("2026 年 12 月"))

    def test_seven_promised_three_rendered_is_an_error(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, title="7 个产品资产，各自独立验收", items=3),
            page(3, title="四个阶段", items=4),
        ]))
        mismatch = [item for item in result["findings"]
                    if item["code"] == "claim_count_mismatch"]
        self.assertEqual(1, len(mismatch), result["findings"])
        self.assertEqual(2, mismatch[0]["page"])
        self.assertEqual(7, mismatch[0]["claimed"])
        self.assertEqual(3, mismatch[0]["rendered"])
        self.assertFalse(result["ok"])

    def test_explicit_claim_items_overrides_inference(self):
        # 标题里的数字是章节编号时，作者可以显式声明，不靠猜。
        result = deck.review(document(pages=[
            page(1, title="3 个阶段：立项、验证、复购", claim_items=3, items=3),
        ]))
        self.assertFalse([item for item in result["findings"]
                          if item["code"] == "claim_count_mismatch"])


    def test_promised_count_without_measured_items_is_not_a_pass(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, title="7 个产品资产，各自独立验收", items=None),
            page(3),
        ]))
        self.assertEqual("UNCHECKED", result["verdict"])
        self.assertIn("claim_counts", result["unchecked"])
        self.assertTrue([item for item in result["findings"]
                         if item["code"] == "claim_count_unverified"])


class LegibilityTest(unittest.TestCase):
    def test_body_below_the_canvas_floor_is_an_error(self):
        result = deck.review(document(type_scale={"body": 12, "title": 44}))
        self.assertTrue([item for item in result["findings"]
                         if item["code"] == "type_below_floor"])

    def test_page_level_font_is_checked_too(self):
        result = deck.review(document(pages=[page(1, min_font_px=12)]))
        self.assertTrue([item for item in result["findings"]
                         if item["code"] == "type_below_floor"])

    def test_narrower_canvas_scales_the_floor(self):
        self.assertEqual(16.2, deck.type_floor(1440, "body"))
        self.assertEqual(18.0, deck.type_floor(1600, "body"))

    def test_text_over_and_under_budget(self):
        over = deck.review(document(pages=[page(1, text_chars=620)]))
        under = deck.review(document(pages=[page(1, text_chars=18)]))
        self.assertTrue([item for item in over["findings"]
                         if item["code"] == "text_over_budget"])
        self.assertTrue([item for item in under["findings"]
                         if item["code"] == "text_under_budget"])
        # 封面允许稀疏
        cover = deck.review(document(pages=[page(1, role="cover", text_chars=12)]))
        self.assertFalse([item for item in cover["findings"]
                          if item["code"] == "text_under_budget"])


class ThemeComfortTest(unittest.TestCase):
    def test_alternating_light_and_dark_is_an_error(self):
        pages = [page(index, theme="light" if index % 2 else "dark")
                 for index in range(1, 7)]
        result = deck.review(document(pages=pages, spine=[
            {"section": "S1", "takeaway": "判断", "pages": [1, 2, 3, 4, 5, 6]},
        ]))
        self.assertTrue([item for item in result["findings"]
                         if item["code"] == "theme_alternation"], result["findings"])

    def test_section_level_theme_change_is_fine(self):
        pages = [page(index, theme="light" if index <= 3 else "dark")
                 for index in range(1, 7)]
        result = deck.review(document(pages=pages, spine=[
            {"section": "S1", "takeaway": "判断", "pages": [1, 2, 3, 4, 5, 6]},
        ]))
        self.assertFalse([item for item in result["findings"]
                          if item["code"] == "theme_alternation"])


class StageGeometryTest(unittest.TestCase):
    def test_stage_without_centering_lands_bottom_right(self):
        # left:50%;top:50% 但没有 translate(-50%,-50%) 时，内容块的实际位置。
        result = deck.review(document(pages=[page(1, geometry={
            "x": 0.5, "y": 0.5, "w": 0.9, "h": 0.56,
        })]))
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("page_off_center", codes)
        self.assertIn("page_outside_safe_area", codes)

    def test_centered_content_passes(self):
        result = deck.review(document(pages=[page(1, geometry={
            "x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8,
        })]))
        codes = {item["code"] for item in result["findings"]}
        self.assertNotIn("page_off_center", codes)
        self.assertNotIn("page_outside_safe_area", codes)


class InformationLossTest(unittest.TestCase):
    def test_anchor_never_covered_is_an_error(self):
        result = deck.review(document(anchors=[
            {"id": "A1", "text": "已核验", "must_cover": True},
            {"id": "A2", "text": "采购标准转向结果", "must_cover": True},
        ]))
        detail = [item for item in result["findings"] if item["code"] == "anchor_uncovered"]
        self.assertEqual(1, len(detail))
        self.assertEqual("A2", detail[0]["anchor"])

    def test_spine_without_takeaway_or_pages_is_an_error(self):
        result = deck.review(document(spine=[
            {"section": "S1", "takeaway": "", "pages": [1, 2, 3]},
            {"section": "S2", "takeaway": "有判断但没有页", "pages": []},
        ]))
        codes = [item["code"] for item in result["findings"]]
        self.assertIn("spine_missing_takeaway", codes)
        self.assertIn("spine_gap", codes)

    def test_pages_outside_the_spine_are_reported(self):
        result = deck.review(document(
            spine=[{"section": "S1", "takeaway": "判断", "pages": [1, 2]}],
            pages=[page(1), page(2), page(3)]))
        self.assertTrue([item for item in result["findings"]
                         if item["code"] == "page_outside_spine"])

    def test_visual_must_name_subject_claim_and_source(self):
        result = deck.review(document(pages=[page(1, visual={"subject": "玻璃板"})]))
        item = [row for row in result["findings"]
                if row["code"] == "visual_without_basis"]
        self.assertTrue(item)
        self.assertIn("carries", item[0]["detail"])

    def test_repetition_and_missing_notes_stay_advisory(self):
        pages = [page(index, component="argument.split", notes="")
                 for index in range(1, 4)]
        result = deck.review(document(pages=pages, spine=[
            {"section": "S1", "takeaway": "判断", "pages": [1, 2, 3]},
        ]))
        codes = [item["code"] for item in result["findings"]]
        self.assertIn("component_repetition", codes)
        self.assertIn("missing_notes", codes)
        self.assertTrue(result["ok"], "提示级问题不应判定整份 deck 失败")

    def test_boundary_is_stated(self):
        result = deck.review(document())
        self.assertIn("人工复核", result["boundary"])


if __name__ == "__main__":
    unittest.main()


class MeasuredLayoutTest(unittest.TestCase):
    """浏览器能测到的东西必须能被判，测不到就不能给 PASS。"""

    def creative_doc(self, **overrides):
        body = {
            "schema": deck.SCHEMA,
            "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": [page(1, role="argument", body_font_px=20, geometry={
                "x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})],
        }
        body.update(overrides)
        return body

    def test_creative_without_measurements_is_unchecked_not_pass(self):
        result = deck.review({
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "pages": [{"index": 1, "role": "argument", "component": "custom",
                       "title": "页", "text_chars": 180, "notes": "讲"}],
        })
        self.assertEqual("UNCHECKED", result["verdict"])
        self.assertIsNone(result["ok"])
        self.assertIn("type_floor", result["unchecked"])
        self.assertIn("geometry", result["unchecked"])

    def test_creative_with_measurements_is_judged_not_unchecked(self):
        result = deck.review(self.creative_doc())
        self.assertNotEqual("UNCHECKED", result["verdict"], result["findings"])
        self.assertTrue(result["dimensions"]["geometry"])
        self.assertTrue(result["dimensions"]["type_floor"])

    def test_measured_theme_flip_and_item_count_are_caught(self):
        pages = [
            page(index, theme="light" if index % 2 else "dark",
                 body_font_px=20, geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})
            for index in range(1, 7)
        ]
        pages[1]["title"] = "7 个产品资产，各自独立验收"
        pages[1]["items"] = 3
        result = deck.review(self.creative_doc(pages=pages))
        codes = {item["code"] for item in result["findings"]}
        self.assertIn("theme_alternation", codes)
        self.assertIn("claim_count_mismatch", codes)
        self.assertFalse(result["ok"])

    def test_underfilled_page_is_an_error(self):
        result = deck.review(self.creative_doc(pages=[
            page(1, role="argument", body_font_px=20,
                 geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.34})]))
        item = [row for row in result["findings"] if row["code"] == "page_underfilled"]
        self.assertTrue(item, result["findings"])
        self.assertEqual(0.34, item[0]["fill"])
        self.assertFalse(result["ok"])

    def test_sparse_section_page_is_exempt(self):
        result = deck.review(self.creative_doc(pages=[
            page(1, role="section", body_font_px=20,
                 geometry={"x": 0.05, "y": 0.3, "w": 0.9, "h": 0.2})]))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "page_underfilled"])

    def test_top_heavy_page_is_a_warning(self):
        result = deck.review(self.creative_doc(pages=[
            page(1, role="argument", body_font_px=20,
                 geometry={"x": 0.05, "y": 0.10, "w": 0.9, "h": 0.55})]))
        item = [row for row in result["findings"] if row["code"] == "page_top_heavy"]
        self.assertTrue(item, result["findings"])
        self.assertTrue(result["ok"], "偏上是提示，不单独判失败")

    def test_overflow_is_an_error(self):
        result = deck.review(self.creative_doc(pages=[
            page(1, role="argument", body_font_px=20, overflow=True,
                 geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})]))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "page_overflow"])

    def test_measured_body_font_is_checked_and_covers_are_exempt(self):
        small = deck.review(self.creative_doc(pages=[
            page(1, role="argument", body_font_px=13,
                 geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})]))
        self.assertTrue([row for row in small["findings"]
                         if row["code"] == "type_below_floor"])
        cover = deck.review(self.creative_doc(pages=[
            page(1, role="cover", body_font_px=11,
                 geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.6})]))
        self.assertFalse([row for row in cover["findings"]
                          if row["code"] == "type_below_floor"])


class RegionAuditTest(unittest.TestCase):
    """整页平均会掩盖「右栏很小/空着」「卡片中空」「压页脚」。"""

    def doc(self, **overrides):
        body = {
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": [page(1, role="argument", body_font_px=20, geometry={
                "x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})],
        }
        body.update(overrides)
        return body

    def page_with(self, **overrides):
        body = page(1, role="argument", body_font_px=20,
                    geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})
        body.update(overrides)
        return body

    @staticmethod
    def region(chars=120, font=20, height=0.6, top=0.1):
        return {"chars": chars, "body_font_px": font, "top": top,
                "bottom": top + height, "height": height}

    def test_smaller_column_is_flagged_even_when_page_average_passes(self):
        result = deck.review(self.doc(pages=[self.page_with(regions={
            "left": self.region(font=20), "right": self.region(font=12)})]))
        item = [row for row in result["findings"]
                if row["code"] == "region_type_below_floor"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("right", item[0]["region"])

    def test_region_font_is_not_double_reported_when_page_is_small(self):
        result = deck.review(self.doc(pages=[self.page_with(body_font_px=13, regions={
            "left": self.region(font=13), "right": self.region(font=13)})]))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "region_type_below_floor"])
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "type_below_floor"])

    def test_empty_column_is_flagged_when_page_height_is_fine(self):
        result = deck.review(self.doc(pages=[self.page_with(regions={
            "left": self.region(height=0.8), "right": self.region(chars=80, height=0.3)})]))
        item = [row for row in result["findings"] if row["code"] == "region_underfilled"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("right", item[0]["region"])

    def test_region_underfill_is_not_double_reported_with_page_underfill(self):
        result = deck.review(self.doc(pages=[self.page_with(
            geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.4},
            regions={"left": self.region(height=0.3),
                     "right": self.region(height=0.3)})]))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "region_underfilled"])
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "page_underfilled"])

    def test_footer_overlap_is_an_error(self):
        result = deck.review(self.doc(pages=[self.page_with(
            footer_top=0.89, geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.85})]))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "footer_overlap"])

    def test_card_gap_severity(self):
        error = deck.review(self.doc(pages=[self.page_with(card_gap=0.65)]))
        warning = deck.review(self.doc(pages=[self.page_with(card_gap=0.45)]))
        self.assertTrue([row for row in error["findings"]
                         if row["code"] == "card_internal_gap"
                         and row["severity"] == "error"])
        self.assertTrue([row for row in warning["findings"]
                         if row["code"] == "card_internal_gap"
                         and row["severity"] == "warning"])
        self.assertTrue(warning["ok"], "0.45 只是提示")

    def test_empty_block_and_broken_media_are_errors(self):
        empty = deck.review(self.doc(pages=[self.page_with(empty_blocks=5)]))
        broken = deck.review(self.doc(pages=[self.page_with(broken_media=2)]))
        self.assertTrue([row for row in empty["findings"]
                         if row["code"] == "empty_block"])
        self.assertTrue([row for row in broken["findings"]
                         if row["code"] == "broken_media"])


class NarrativeAuditTest(unittest.TestCase):
    """投资人 BP 的十节叙事：缺哪一节就点名，不靠人逐页回想。"""

    BEATS = ("problem", "customer", "solution", "proof", "market",
             "competition", "model", "traction", "team", "ask")

    def doc(self, beats=None, **overrides):
        pages = [page(index, role="argument", body_font_px=20,
                      geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})
                 for index in range(1, 11)]
        body = {
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": pages,
            "narrative": {"kind": "investor", "beats": (
                beats if beats is not None else
                [{"id": beat, "label": deck.NARRATIVE_LABELS[beat], "pages": [index]}
                 for index, beat in enumerate(self.BEATS, start=1)])},
        }
        body.update(overrides)
        return body

    def test_complete_investor_narrative_has_no_gap(self):
        result = deck.review(self.doc())
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "narrative_gap"], result["findings"])

    def test_missing_beat_is_an_error(self):
        beats = [{"id": beat, "pages": [index]}
                 for index, beat in enumerate(self.BEATS, start=1) if beat != "competition"]
        result = deck.review(self.doc(beats=beats))
        item = [row for row in result["findings"] if row["code"] == "narrative_gap"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("competition", item[0]["beat"])

    def test_beat_pointing_to_missing_page_is_an_error(self):
        beats = [{"id": beat, "pages": [index]}
                 for index, beat in enumerate(self.BEATS, start=1)]
        beats[-1]["pages"] = [99]
        result = deck.review(self.doc(beats=beats))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "narrative_gap" and row.get("beat") == "ask"])

    def test_creative_without_narrative_is_a_warning(self):
        result = deck.review(self.doc(narrative=None))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "narrative_undeclared"])
        self.assertTrue(result["ok"], "只有提示，不应判失败")

    def test_visual_evidence_is_required_for_long_decks(self):
        result = deck.review(self.doc())
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "visual_evidence_missing"])
        pages = self.doc()["pages"]
        pages[0]["role"] = "chart"
        with_chart = deck.review(self.doc(pages=pages))
        self.assertFalse([row for row in with_chart["findings"]
                          if row["code"] == "visual_evidence_missing"])


class DeckDiffTest(unittest.TestCase):
    """改版对比：删了哪页、加了哪页、哪页主张变了。"""

    def test_removed_added_and_changed_pages(self):
        old = {"pages": [
            {"index": 1, "title": "封面"},
            {"index": 2, "title": "市场", "claim": "市场很大"},
            {"index": 3, "title": "竞争"},
        ]}
        new = {"pages": [
            {"index": 1, "title": "封面"},
            {"index": 2, "title": "市场", "claim": "市场很小"},
            {"index": 4, "title": "新增融资页"},
        ]}
        diff = deck.diff_documents(old, new)
        self.assertEqual([{"page": 3, "title": "竞争"}], diff["removed"])
        self.assertEqual([{"page": 4, "title": "新增融资页"}], diff["added"])
        self.assertEqual(2, diff["changed"][0]["page"])
        self.assertIn("claim", diff["changed"][0]["fields"])


class PageContractTest(unittest.TestCase):
    """读者会报的三句话：第几页、字压住了、这个数字什么意思。

    机器必须能用同一套话复述，否则每次返工都靠人重新对页码、重新指位置。
    """

    def doc(self, pages, **overrides):
        body = {
            "schema": deck.SCHEMA,
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": pages,
        }
        body.update(overrides)
        return body

    @staticmethod
    def block(text, rect, font=20, role="text", **extra):
        row = {"role": role, "text": text, "font": font, "rect": rect}
        row.update(extra)
        return row

    def test_stacked_text_blocks_are_an_error_and_cite_the_printed_label(self):
        pages = [page(4, label="03", blocks=[
            self.block("左侧正文段落", {"x": 0.05, "y": 0.60, "w": 0.40, "h": 0.12}),
            self.block("页脚上方说明", {"x": 0.05, "y": 0.64, "w": 0.40, "h": 0.10}),
        ])]
        result = deck.review(self.doc(pages))
        item = [row for row in result["findings"] if row["code"] == "text_collision"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("03", item[0]["page_label"])
        self.assertEqual(4, item[0]["page"])
        self.assertIn("左侧正文段落", item[0]["detail"])
        self.assertFalse(result["ok"])

    def test_a_nested_box_is_not_a_collision(self):
        pages = [page(1, blocks=[
            self.block("外层卡片文字", {"x": 0.05, "y": 0.10, "w": 0.50, "h": 0.30}),
            dict(self.block("内层数字", {"x": 0.07, "y": 0.12, "w": 0.30, "h": 0.10}), parent=0),
        ])]
        result = deck.review(self.doc(pages))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "text_collision"], result["findings"])

    def test_text_under_the_footer_is_an_error(self):
        pages = [page(1, blocks=[
            self.block("最后一行正文", {"x": 0.06, "y": 0.84, "w": 0.70, "h": 0.10}),
            self.block("OVO LAB / INTELLIGENCE INTO WORK",
                       {"x": 0.06, "y": 0.90, "w": 0.40, "h": 0.06}, role="footer"),
        ])]
        result = deck.review(self.doc(pages))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "chrome_overlap"], result["findings"])

    def test_display_number_without_a_metric_is_an_error(self):
        pages = [page(2, label="02", body_font_px=20, blocks=[
            self.block("5,000万次", {"x": 0.10, "y": 0.30, "w": 0.30, "h": 0.12}, font=64),
        ])]
        result = deck.review(self.doc(pages))
        item = [row for row in result["findings"] if row["code"] == "number_unexplained"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("02", item[0]["page_label"])
        self.assertIn("5,000万次", item[0]["detail"])

    def test_a_metric_that_names_the_number_and_scope_passes(self):
        pages = [page(2, body_font_px=20, blocks=[
            self.block("5,000万次", {"x": 0.10, "y": 0.30, "w": 0.30, "h": 0.12}, font=64),
        ], metrics=[{"value": "5000", "unit": "万次",
                     "label": "Agent 发起的调用",
                     "scope": "Upwork MCP，2026 年累计",
                     "source": "Upwork 2026Q3 财报"}])]
        result = deck.review(self.doc(pages))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "number_unexplained"], result["findings"])
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "metric_incomplete"], result["findings"])

    def test_a_metric_without_scope_is_incomplete(self):
        pages = [page(2, metrics=[{"value": "98", "label": "关注 AI 支出的团队",
                                   "scope": "", "source": "FinOps 调查"}])]
        result = deck.review(self.doc(pages))
        item = [row for row in result["findings"] if row["code"] == "metric_incomplete"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertIn("scope", item[0]["missing"])

    def test_creative_without_measured_boxes_is_unchecked(self):
        result = deck.review({
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": [{"index": 1, "role": "argument", "title": "页",
                       "text_chars": 180, "body_font_px": 20,
                       "geometry": {"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8}}],
        })
        self.assertEqual("UNCHECKED", result["verdict"])
        self.assertIn("collisions", result["unchecked"])

    def test_partial_page_labels_are_a_warning(self):
        result = deck.review(self.doc([
            page(1, label="01"), page(2, label="")]))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "label_partial"], result["findings"])

    def test_diff_reports_the_printed_label(self):
        old = {"pages": [{"index": 1, "label": "01", "title": "封面"}]}
        new = {"pages": [{"index": 1, "label": "01", "title": "封面"},
                         {"index": 2, "label": "02", "title": "市场"}]}
        diff = deck.diff_documents(old, new)
        self.assertEqual([{"page": 2, "title": "市场", "label": "02"}], diff["added"])

    def test_a_big_year_or_page_label_is_not_an_unexplained_metric(self):
        pages = [page(1, label="07", body_font_px=20, blocks=[
            self.block("2026", {"x": 0.10, "y": 0.20, "w": 0.20, "h": 0.10}, font=64),
            self.block("07", {"x": 0.90, "y": 0.90, "w": 0.05, "h": 0.04}, font=48),
        ])]
        result = deck.review(self.doc(pages))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "number_unexplained"], result["findings"])


class RevisionLedgerTest(unittest.TestCase):
    """返工要被记账：同一条问题保持同一身份，新出现的问题算回归。

    2026-12-03 的 BP 会话里，41 页"逐页通过"后仍有 11 页压字；重排第一轮
    又压出 3 处新问题，第二、三轮才收敛。只报数量，看不出"修好两个、压坏三个"。
    """

    def doc(self, blocks, **overrides):
        body = {
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "type_scale": {"body": 20, "title": 44},
            "pages": [page(1, label="03", body_font_px=20, blocks=blocks,
                           geometry={"x": 0.05, "y": 0.1, "w": 0.9, "h": 0.8})],
        }
        body.update(overrides)
        return body

    @staticmethod
    def stacked(second_top):
        return [
            {"role": "text", "text": "左侧正文段落", "font": 20,
             "rect": {"x": 0.05, "y": 0.60, "w": 0.40, "h": 0.12}},
            {"role": "text", "text": "叠上来的说明", "font": 20,
             "rect": {"x": 0.05, "y": second_top, "w": 0.40, "h": 0.10}},
        ]

    def test_same_defect_keeps_its_id_when_the_measurement_moves(self):
        first = deck.review(self.doc(self.stacked(0.66)))
        second = deck.review(self.doc(self.stacked(0.64)))
        left = {row["id"] for row in first["findings"] if row["code"] == "text_collision"}
        right = {row["id"] for row in second["findings"] if row["code"] == "text_collision"}
        self.assertEqual(left, right, (left, right))

    def test_every_error_must_be_fixed_or_named(self):
        blocks = self.stacked(0.64) + [
            {"role": "text", "text": "98%", "font": 64,
             "rect": {"x": 0.62, "y": 0.20, "w": 0.20, "h": 0.10}}]
        result = deck.review(self.doc(blocks))
        errors = [row for row in result["findings"] if row["severity"] == "error"]
        self.assertGreaterEqual(len(errors), 1)
        partial = deck.discharge(result["findings"], [
            {"id": errors[0]["id"], "reason": "这一处是设计稿的叠层说明"}])
        self.assertFalse(partial["ok"])
        self.assertEqual(len(errors) - 1, partial["counts"]["outstanding"])
        full = deck.discharge(result["findings"], [
            {"id": row["id"], "reason": "设计稿的叠层说明"} for row in errors])
        self.assertTrue(full["ok"])
        self.assertEqual(len(errors), full["counts"]["waived"])

    def test_two_revisions_report_regressions_not_just_counts(self):
        old = {"schema": deck.SCHEMA, "verdict": "FAIL", "findings": [
            {"id": "a", "code": "text_collision", "severity": "error", "detail": "旧问题"},
            {"id": "b", "code": "footer_overlap", "severity": "error", "detail": "仍在"},
        ]}
        new = {"schema": deck.SCHEMA, "verdict": "FAIL", "findings": [
            {"id": "b", "code": "footer_overlap", "severity": "error", "detail": "仍在"},
            {"id": "c", "code": "chrome_overlap", "severity": "error", "detail": "新压字"},
        ]}
        result = deck.diff_reviews(old, new)
        self.assertEqual(1, result["counts"]["resolved"])
        self.assertEqual(1, result["counts"]["new_errors"])
        self.assertEqual(["a"], [row["id"] for row in result["resolved"]])
        self.assertEqual(["c"], [row["id"] for row in result["regressions"]])

    def test_adjacent_pages_arguing_the_same_thing_get_merged(self):
        same = "企业按可验收的项目范围采购专业工作，不再按人头估算工时"
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, title="采购单位从岗位转向项目", claim=same),
            page(3, title="采购单位从岗位转向项目", claim=same),
        ]))
        self.assertTrue([row for row in result["findings"]
                         if row["code"] == "argument_repeated"], result["findings"])

    def test_a_merged_page_is_reported_as_moved_not_deleted(self):
        old = {"pages": [
            {"index": 10, "title": "做什么与不做什么"},
            {"index": 11, "title": "有预算与可服务市场"},
            {"index": 12, "title": "数据资产"},
        ]}
        new = {"pages": [
            {"index": 9, "title": "做什么与不做什么"},
            {"index": 10, "title": "有预算与可服务市场"},
            {"index": 11, "title": "数据资产"},
        ]}
        diff = deck.diff_documents(old, new)
        self.assertEqual([], diff["removed"])
        self.assertEqual([], diff["added"])
        self.assertEqual(3, diff["counts"]["moved"])
        self.assertEqual({"from": 12, "to": 11, "title": "数据资产"}, diff["moved"][2])

    def test_a_numeric_claim_without_evidence_is_an_error(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, claim="复杂交付占比提升 30%", covers=[]),
            page(3, claim="客户开始按项目范围采购", covers=[]),
        ]))
        item = [row for row in result["findings"] if row["code"] == "claim_uncited"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("error", item[0]["severity"])
        self.assertFalse(result["ok"])

    def test_a_trend_claim_without_evidence_is_a_warning(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, claim="需求正在向复杂交付集中", covers=[]),
            page(3, claim="客户开始按项目范围采购", covers=[]),
        ]))
        item = [row for row in result["findings"] if row["code"] == "claim_uncited"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertEqual("warning", item[0]["severity"])

    def test_citing_evidence_clears_the_claim_check(self):
        result = deck.review(document(pages=[
            page(1, role="cover", component="brand.cover"),
            page(2, claim="复杂交付占比提升 30%", covers=["A1"]),
            page(3, claim="需求正在向复杂交付集中", covers=["A1"]),
        ]))
        self.assertFalse([row for row in result["findings"]
                          if row["code"] == "claim_uncited"], result["findings"])
