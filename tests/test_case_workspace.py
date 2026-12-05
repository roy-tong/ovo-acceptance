from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace

from ovo_acceptance import casebook


class CaseWorkspaceTest(unittest.TestCase):
    def test_run_root_uses_registry_workspace(self) -> None:
        registry = Path("/tmp/ovo-ws/01-族级文档/ovo-真实任务资产库/registry/cases.jsonl")
        args = SimpleNamespace(root=".", run_root="01-族级文档/ovo-真实任务资产库/runs")
        self.assertEqual(
            Path("/tmp/ovo-ws/01-族级文档/ovo-真实任务资产库/runs").resolve(),
            casebook._run_root(args, registry),
        )

    def test_absolute_run_root_is_preserved(self) -> None:
        registry = Path("/tmp/ovo-ws/01-族级文档/ovo-真实任务资产库/registry/cases.jsonl")
        args = SimpleNamespace(root=".", run_root="/tmp/ovo-runs")
        self.assertEqual(Path("/tmp/ovo-runs").resolve(), casebook._run_root(args, registry))


class IncidentBookTest(unittest.TestCase):
    """`case incidents` 是只读全景，不能因为某条记录少写一段就整份崩掉。"""

    @staticmethod
    def _incident(**overrides):
        row = {
            "incident_id": "I-TEST-1",
            "case_id": "X-TEST-1",
            "status": "fixed",
            "title": "测试条目",
            "symptom": "某处报错",
            "root_cause": "product",
            "resolution": {"current": "已修", "fix_evidence": ["a.py"]},
            "source_sessions": [{"host": "claude", "id": "local"}],
            "current_evidence": [{"path": "a.py"}],
        }
        row.update(overrides)
        return row

    def test_a_resolution_without_unresolved_still_renders(self):
        text = casebook.render_incidents([self._incident()])
        self.assertIn("当前证据：已修", text)
        self.assertIn("未解决/边界：（未单独记录）", text)
        self.assertIn("当时解决：（未单独记录）", text)

    def test_a_plain_string_resolution_still_renders(self):
        text = casebook.render_incidents([self._incident(resolution="当时写成了这句话")])
        self.assertIn("当前证据：当时写成了这句话", text)

    def test_status_overview_counts_every_status(self):
        rows = [self._incident(status="open"), self._incident(incident_id="I-TEST-2")]
        text = casebook.render_incidents(rows)
        self.assertIn("- 未解决：1", text)
        self.assertIn("- 已固化：1", text)


if __name__ == "__main__":
    unittest.main()
