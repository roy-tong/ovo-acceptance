#!/usr/bin/env python3
"""守卫自身也要被守卫：合成一个坏仓库，确认 `scripts/suite_integrity.py` 会变红。

没有这条时，家族级收集完整性检查可以在脚本写错、静默跳过全部文件的情况下
一直打印 PASS——那正是它要防的那种失败。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "suite_integrity.py"

BROKEN = '''import unittest


class Duplicated(unittest.TestCase):
    def test_first_copy(self):
        self.assertTrue(True)


class NotATestCase:
    def test_never_collected(self):
        self.assertTrue(True)


class Duplicated(unittest.TestCase):
    def test_second_copy(self):
        self.assertTrue(True)
'''


class SuiteIntegrityGuardTest(unittest.TestCase):
    def _run(self, repo: Path) -> tuple[int, dict]:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", f"fixture={repo}", "--json"],
            text=True, capture_output=True, timeout=300,
        )
        return done.returncode, json.loads(done.stdout)

    def test_a_duplicated_class_turns_the_guard_red(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "tests").mkdir()
            (repo / "tests" / "test_broken.py").write_text(BROKEN, encoding="utf-8")
            code, payload = self._run(repo)
        self.assertEqual(1, code, payload)
        row = payload["repos"][0]
        self.assertEqual("FAIL", row["status"])
        joined = "\n".join(row["problems"])
        self.assertIn("重名定义", joined)
        self.assertIn("Duplicated", joined)
        # 3 条 `def test_` 只收集到 1 条：两条被覆盖或没继承 TestCase。
        self.assertEqual(3, row["defined"])
        self.assertEqual(1, row["collected"])

    def test_a_clean_repo_stays_green(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "tests").mkdir()
            (repo / "tests" / "test_ok.py").write_text(
                "import unittest\n\n\nclass OkTest(unittest.TestCase):\n"
                "    def test_one(self):\n        self.assertTrue(True)\n",
                encoding="utf-8")
            code, payload = self._run(repo)
        self.assertEqual(0, code, payload)
        self.assertEqual("PASS", payload["repos"][0]["status"])


if __name__ == "__main__":
    unittest.main()
