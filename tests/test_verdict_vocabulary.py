"""判决词只有一套：七判决 + 五态，且必须与契约文件逐字一致。

这一组断言防的是已经发生过的那类事故：`PASS_WITH_WARNING`（ovo_content）、
`PASS_WITH_WARNINGS`（preflight、Growovo 策略体检）、`PASS`（deck 汇总）三种
写法同时存在，消费者按 `verdict` 分支就会踩空；而 deck 汇总判 PASS 让「标题只有
主题词」的稿子一路绿灯。

三层守卫：

1. `ovo_acceptance.verdicts` 的两个集合与 `contracts/family-vocabulary.json` 相等；
2. 四个内容审查的实际输出落在声明集合里（不是靠读源码猜）；
3. 五个仓库的源码里不再出现 `PASS_WITH_WARNING` / `PASS_WITH_WARNINGS`。
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from ovo_acceptance import verdicts as family
from ovo_content import boundary, deck, language, tables

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent

#: 逐字禁止的旧拼法。用正则而不是两个字符串常量，是为了连 `PASS_WITH_WARNINGS`
#: 这种复数写法一起挡住。
RETIRED_SPELLING = re.compile(r"PASS_WITH_WARNING")

#: 扫源码的范围：本仓库的三个包 + 脚本，以及四个产品的源码目录（存在才扫）。
LOCAL_SOURCE_DIRS = (ROOT / "ovo_content", ROOT / "ovo_acceptance", ROOT / "scripts")
SIBLING_SOURCE_DIRS = (
    FAMILY / "Askovo",
    FAMILY / "Growovo" / "代码仓库" / "Growovo",
    FAMILY / "Verovo" / "代码仓库",
    FAMILY / "Folovo",
)
SELF = Path(__file__).resolve()

#: 允许出现旧词的地方：这组守卫自己，和专门讲这段历史的 verdicts 模块。
ALLOWED_FILES = {SELF, (ROOT / "ovo_acceptance" / "verdicts.py").resolve()}

#: 扫描时跳过的目录：运行中间物、历史版本、私有夹具，以及产品仓库里由任务生成的
#: `data/` 快照（`data/state/scheduled-builds/<hash>/mkt.py` 是整份代码的副本，
#: 改源码不会改到它，扫它只会制造假红）。
SKIP_PARTS = {"临时工作区", "90-历史版本", "benchmarks-private", "data", "profiles", ".git"}


def _contract():
    return json.loads((ROOT / "contracts" / "family-vocabulary.json").read_text(encoding="utf-8"))


class DeclaredSetTest(unittest.TestCase):
    def test_canonical_matches_the_contract_file(self):
        declared = _contract()["verdicts"]["canonical"]
        self.assertEqual(declared, list(family.CANONICAL))

    def test_check_level_translation_matches_the_proof_source(self):
        declared = _contract()["verdicts"]["sources"]["proof"]
        self.assertEqual(declared, family.CHECK_TO_CANONICAL)

    def test_check_level_words_are_exactly_the_translated_ones(self):
        self.assertEqual(sorted(family.CHECK_LEVEL), sorted(family.CHECK_TO_CANONICAL))

    def test_every_check_level_word_translates_into_the_canonical_set(self):
        for word, target in family.CHECK_TO_CANONICAL.items():
            self.assertIn(target, family.CANONICAL, word)

    def test_more_than_one_canonical_verdict_counts_as_passing(self):
        self.assertTrue(family.is_pass("PASS"))
        self.assertTrue(family.is_pass("PASS_WITH_GAP"))
        for word in ("FAIL", "BLOCKED", "UNPROVEN", "EXPIRED", "NOT_APPLICABLE", None):
            self.assertFalse(family.is_pass(word), word)


class AggregateRuleTest(unittest.TestCase):
    def test_errors_win_over_everything(self):
        self.assertEqual("FAIL", family.aggregate(errors=1, unchecked=2, warnings=3))

    def test_not_measured_outranks_a_remark(self):
        self.assertEqual("UNCHECKED", family.aggregate(unchecked=1, warnings=9))

    def test_a_remark_is_a_gap_not_a_pass(self):
        self.assertEqual("PASS_WITH_GAP", family.aggregate(warnings=1))

    def test_nothing_found_is_a_plain_pass(self):
        self.assertEqual("PASS", family.aggregate())


class ContentReviewEmitsCanonicalWordsTest(unittest.TestCase):
    """真的跑一遍四个审查，看它们吐出来的词。"""

    def assert_canonical(self, result):
        self.assertIn(result["verdict"], family.CANONICAL, result["verdict"])

    def test_boundary_remark_is_a_gap(self):
        result = boundary.audit_text(
            "# 结论\n\n这不证明结果。\n\n这不等于交付。\n\n这仍需人工复核。\n")
        self.assertEqual("PASS_WITH_GAP", result["verdict"])
        self.assert_canonical(result)

    def test_language_remark_is_a_gap(self):
        result = language.audit_text("我们赋能客户，打造一站式闭环。\n")
        self.assertEqual("PASS_WITH_GAP", result["verdict"])
        self.assert_canonical(result)

    def test_table_remark_is_a_gap(self):
        result = tables.review_markdown(
            "| 公司 | 产品 |\n|---|---|\n"
            "| 优必选 | U1 |\n| 松延动力 | Hobbs |\n| SomniaLab | 陪伴 |\n")
        self.assertEqual("PASS_WITH_GAP", result["verdict"])
        self.assert_canonical(result)

    def test_deck_remark_is_a_gap(self):
        result = deck.review({
            "schema": deck.SCHEMA, "canvas": {"width": 1600, "height": 900},
            "pages": [{"index": 1, "role": "argument", "component": "argument.split",
                       "title": "判断", "claim": "这一页要让读者带走一句判断",
                       "items": 1, "text_chars": 120}],
        })
        self.assertEqual("PASS_WITH_GAP", result["verdict"])
        self.assert_canonical(result)

    def test_a_failed_review_is_fail_and_an_unmeasured_deck_is_not_a_pass(self):
        failed = language.audit_text(
            "# 方案\n\n这条链的 context_key 是 ctx-1，状态为 needs-validation。\n")
        self.assertEqual("FAIL", failed["verdict"])
        unmeasured = deck.review({
            "schema": deck.SCHEMA, "mode": "creative",
            "canvas": {"width": 1600, "height": 900},
            "pages": [{"index": 1, "role": "argument", "component": "custom",
                       "title": "页", "text_chars": 180}],
        })
        self.assertEqual("UNCHECKED", unmeasured["verdict"])
        # UNCHECKED 不在七判决里，但它有登记的翻译，且翻译结果是 UNPROVEN。
        self.assertEqual("UNPROVEN", family.to_canonical(unmeasured["verdict"]))


class PreflightSchemaTest(unittest.TestCase):
    def test_preflight_statuses_are_canonical_words(self):
        schema = json.loads((ROOT / "contracts" / "preflight.schema.json").read_text(encoding="utf-8"))
        statuses = schema["properties"]["status"]["enum"]
        for word in statuses:
            self.assertIn(word, family.CANONICAL, word)


class RetiredSpellingTest(unittest.TestCase):
    """源码里不许再出现旧拼法；出现了就指名到行。"""

    def _py_files(self, base: Path):
        if not base.is_dir():
            return []
        for path in base.rglob("*.py"):
            if set(path.relative_to(base).parts) & SKIP_PARTS:
                continue
            if path.resolve() in ALLOWED_FILES:
                continue
            yield path

    def test_no_source_file_keeps_the_retired_spelling(self):
        # 先证明这次真的扫到了东西：目录改名或路径写错时，扫 0 个文件也会
        # 报「没有旧拼法」，那是假通过，和它要防的是同一件事。
        if not any(base.is_dir() for base in SIBLING_SOURCE_DIRS):
            raise unittest.SkipTest("产品仓库不在，家族源码扫描不可用")
        missing = [str(base) for base in LOCAL_SOURCE_DIRS + SIBLING_SOURCE_DIRS
                   if not base.is_dir()]
        self.assertEqual([], missing, "扫描目录不存在，守卫会假通过：%s" % missing)
        scanned = 0
        hits = []
        for base in LOCAL_SOURCE_DIRS + SIBLING_SOURCE_DIRS:
            for path in self._py_files(base):
                scanned += 1
                text = path.read_text(encoding="utf-8", errors="replace")
                for number, line in enumerate(text.splitlines(), start=1):
                    if RETIRED_SPELLING.search(line):
                        hits.append("%s:%d" % (path.relative_to(FAMILY), number))
        self.assertGreaterEqual(scanned, 1000,
                                "只扫到 %d 个源码文件，明显少于家族实际规模" % scanned)
        self.assertEqual([], hits,
                         "判决词统一后不该再有 PASS_WITH_WARNING(S)：%s" % hits)


if __name__ == "__main__":
    unittest.main()
