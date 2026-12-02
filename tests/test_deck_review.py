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

    def test_a_clean_deck_passes(self):
        result = deck.review(document())
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual("PASS", result["verdict"])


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

    def test_creative_with_measurements_can_pass(self):
        result = deck.review(self.creative_doc())
        self.assertEqual("PASS", result["verdict"], result["findings"])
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
