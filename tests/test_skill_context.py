"""E-02 守卫：SKILL.md 的上下文重量要可测，搬走的段落不能变成断链。

E-02 一直是「把 SKILL.md 里能搬的搬进 references/」，但搬完没有数。没有数的时候
压缩只是一次性动作：下一个 agent 再加三段，文件就长回去了，而且没人发现
SKILL.md 指向的参考文件到底存不存在。

这里锁三件事：

* 每个 skill 的 SKILL.md 都在预算内，超了就是红（要压缩，或显式上调并说明）；
* SKILL.md 里指向 `references/...` 的链接必须真的存在——压缩不能靠制造断链完成；
* 报告只读：不移动、不改写任何 SKILL.md。
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ovo_acceptance import skill_context  # noqa: E402

FAMILY = ROOT.parent


def _write_skill(base: Path, name: str, text: str) -> Path:
    folder = base / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(text, encoding="utf-8")
    return folder


class MeasureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="skill-context-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_line_count_budget_and_tokens(self):
        folder = _write_skill(self.tmp, "askovo", "# t\n" + "line\n" * 10)
        row = skill_context.measure_skill(folder)
        self.assertEqual(11, row["lines"])
        self.assertEqual(skill_context.BUDGETS["askovo"], row["budget_lines"])
        self.assertFalse(row["over_budget"])
        self.assertGreater(row["estimated_tokens"], 0)

    def test_over_budget_is_flagged_not_silently_truncated(self):
        folder = _write_skill(self.tmp, "verovo", "line\n" * 400)
        row = skill_context.measure_skill(folder)
        self.assertTrue(row["over_budget"])
        self.assertLess(row["headroom_lines"], 0)
        # 只报告，不改文件
        self.assertEqual(400, len((folder / "SKILL.md").read_text(encoding="utf-8").splitlines()))

    def test_unknown_skill_still_gets_a_default_budget(self):
        folder = _write_skill(self.tmp, "brand-new-skill", "x\n")
        row = skill_context.measure_skill(folder)
        self.assertEqual(skill_context.DEFAULT_BUDGET, row["budget_lines"])

    def test_missing_reference_is_reported(self):
        folder = _write_skill(
            self.tmp, "folovo",
            "见 [references/gone.md](references/gone.md) 与 `references/also-gone.md`。\n")
        row = skill_context.measure_skill(folder)
        self.assertEqual(["references/also-gone.md", "references/gone.md"],
                         row["missing_references"])

    def test_existing_reference_resolves(self):
        folder = _write_skill(self.tmp, "folovo",
                              "见 [references/kept.md](references/kept.md)。\n")
        (folder / "references").mkdir()
        (folder / "references" / "kept.md").write_text("x", encoding="utf-8")
        self.assertEqual([], skill_context.measure_skill(folder)["missing_references"])

    def test_report_is_read_only(self):
        folder = _write_skill(self.tmp, "askovo", "# t\n")
        before = (folder / "SKILL.md").read_bytes()
        skill_context.report(self.tmp)
        self.assertEqual(before, (folder / "SKILL.md").read_bytes())
        self.assertEqual([], skill_context.report(self.tmp)["over_budget"])

    def test_missing_root_is_empty_not_an_error(self):
        payload = skill_context.report(self.tmp / "nope")
        self.assertEqual([], payload["skills"])
        self.assertEqual(0, payload["totals"]["skills"])
        self.assertIn("上下文重量", skill_context.render(payload))


class RealSkillBudgetTests(unittest.TestCase):
    """产品源码不在时跳过（ovo-acceptance 可单独取用）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = skill_context.report(FAMILY)
        cls.skills = [row for row in cls.payload["skills"] if row.get("present")]

    def test_products_are_present_in_the_family_checkout(self):
        if not self.skills:
            self.skipTest("family checkout not present")
        names = {row["skill"] for row in self.skills}
        self.assertIn("askovo", names)
        self.assertIn("growovo-gtm", names)

    def test_every_skill_is_within_its_line_budget(self):
        if not self.skills:
            self.skipTest("family checkout not present")
        rows = {row["skill"]: row for row in self.skills}
        for name, budget in skill_context.BUDGETS.items():
            if name not in rows:
                continue
            with self.subTest(skill=name):
                self.assertLessEqual(rows[name]["lines"], budget,
                                     "%s 超预算：要么压缩，要么显式上调 BUDGETS 并说明理由" % name)

    def test_no_reference_link_is_broken(self):
        if not self.skills:
            self.skipTest("family checkout not present")
        for row in self.skills:
            with self.subTest(skill=row["skill"]):
                self.assertEqual([], row["missing_references"])

    def test_moved_content_is_still_reachable(self):
        """Growovo 第 0 步整段搬进 references 后，SKILL.md 必须还指着它。"""
        if not self.skills:
            self.skipTest("family checkout not present")
        row = next(item for item in self.skills if item["skill"] == "growovo-gtm")
        self.assertIn("references/goal-and-channel-selection.md", row["references"])
        target = Path(row["path"]).parent / "references" / "goal-and-channel-selection.md"
        self.assertTrue(target.is_file())
        text = target.read_text(encoding="utf-8")
        # 搬走的段落不能只剩标题：命令与两条硬规则要还在参考层里
        self.assertIn("goal select", text)
        self.assertIn("channel plan", text)
        self.assertIn("venue", text)


if __name__ == "__main__":
    unittest.main()
