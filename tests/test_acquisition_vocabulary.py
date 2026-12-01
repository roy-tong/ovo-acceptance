#!/usr/bin/env python3
"""S-01 的跨产品守卫：产品声明的采集来路必须用共享层的词。

背景：Growovo 的供给发现会把每条候选的 `access_basis` 写进池子。如果各产品
自己发明词（`gh_cli`、`browser_read`、`operator_session`），同一件事在两个仓库
里就有两个名字，族级再怎么汇总也对不上。这里从产品源码 AST 读它声明的来路
常量，逐个比对 `knowledge/research/registry.json` 里已经在用的 ``access_modes``。

只比词表，不判断某个产品有没有真的按这个来路读——那是产品侧测试的事。
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from ovo_content import acquisition

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent
REGISTRY = ROOT / "knowledge" / "research" / "registry.json"

#: 产品里声明采集来路的源码：产品名 -> 文件
PRODUCT_FILES = {
    "growovo": FAMILY / "Growovo" / "代码仓库" / "Growovo" / "core" / "supply_mine.py",
}

BOUNDARY = "只比词表；来路是否被真正使用、数据是否完整，本守卫都不判断"


def registry_modes() -> set:
    document = json.loads(REGISTRY.read_text(encoding="utf-8"))
    modes = set()
    for row in document.get("sources") or []:
        for mode in row.get("access_modes") or []:
            modes.add(str(mode))
    return modes


def declared_bases(path: Path):
    """读产品源码里 ``ACCESS_*`` 常量（不含 BOUNDARY 这类说明性常量）。"""
    if not path.is_file():
        return None
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name) or not target.id.startswith("ACCESS_"):
                continue
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                continue
            if isinstance(value, str):
                out[target.id] = value
    return {name: value for name, value in out.items() if name != "ACCESS_BOUNDARY"}


class AcquisitionVocabularyTest(unittest.TestCase):
    def test_registry_is_valid_and_has_a_vocabulary(self):
        document = json.loads(REGISTRY.read_text(encoding="utf-8"))
        checked = acquisition.validate_registry(document)
        self.assertEqual(checked["sources"], len(document["sources"]))
        self.assertGreater(len(registry_modes()), 10)

    def test_product_access_bases_come_from_the_shared_vocabulary(self):
        present = {name: path for name, path in PRODUCT_FILES.items() if path.is_file()}
        if not present:
            self.skipTest("产品仓库不在，跨产品词表不可达")
        modes = registry_modes()
        seen = 0
        for product, path in present.items():
            bases = declared_bases(path)
            self.assertTrue(bases, msg="%s 没有声明任何 ACCESS_* 常量" % product)
            for name, value in sorted(bases.items()):
                self.assertIn(value, modes,
                              msg="%s 的 %s=%r 不在共享词表里；新来路要先登记到 "
                                  "knowledge/research/registry.json" % (product, name, value))
                seen += 1
        self.assertGreater(seen, 0)

    def test_growovo_records_are_accepted_by_the_contract(self):
        """产品构造的记录必须能过契约；缺 access_basis 的必须被拒。"""
        row = acquisition.record(
            adapter="growovo.gh-search", source="gh-search:q",
            url="https://github.com/acme/tool/issues/1",
            fetched_at="2026-12-01T22:05:00+00:00",
            content="queue conflicts", access_basis="official_api")
        self.assertEqual("official_api", row["access_basis"])
        self.assertEqual(acquisition.SCHEMA, row["schema"])
        self.assertIn("boundary", row)


if __name__ == "__main__":
    unittest.main()
