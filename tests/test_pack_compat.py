"""知识包版本固定：共享比对逻辑，加上跨产品的版本声明一致性。

三条一起看才有意义：
1. ``compare`` 对低于下限、达到上限、读不出日期的版本给出不同结论；
2. 当前 ``knowledge/platforms`` 的 pack_version 落在两个产品各自声明的区间里；
3. 版本声明是从产品源码里读出来的（AST），不是本测试自己编的常量。
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from ovo_content import compat

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent

#: 产品源码里的声明位置：产品名 -> 相对 ovo-lab 的文件
PRODUCT_FILES = {
    "folovo": FAMILY / "Folovo" / "folovo" / "knowledge.py",
    "growovo": FAMILY / "Growovo" / "代码仓库" / "Growovo" / "core" / "knowledge_bridge.py",
}


def pack_version() -> str:
    registry = json.loads(
        (ROOT / "knowledge" / "platforms" / "registry.json").read_text(encoding="utf-8"))
    return str(registry.get("pack_version") or "")


def declared_range(path: Path):
    """从产品源码里读 ``KNOWLEDGE_PACK_RANGE``；读不到返回 None。"""
    if not path.is_file():
        return None
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if "KNOWLEDGE_PACK_RANGE" in targets:
            return ast.literal_eval(node.value)
    return None


class CompareTests(unittest.TestCase):
    def test_version_inside_the_range_is_compatible(self) -> None:
        row = compat.compare("2026.11.30", "2026.11.30", "2027.06.01")
        self.assertEqual("compatible", row["state"])
        self.assertEqual(compat.SCHEMA, row["schema"])

    def test_version_below_the_minimum_is_named(self) -> None:
        row = compat.compare("2026.10.01", "2026.11.30", "2027.06.01")
        self.assertEqual("below_minimum", row["state"])
        self.assertIn("低于", row["reason"])

    def test_upper_bound_is_exclusive(self) -> None:
        self.assertEqual("above_maximum",
                         compat.compare("2027.06.01", "2026.11.30", "2027.06.01")["state"])
        self.assertEqual("compatible",
                         compat.compare("2027.05.31", "2026.11.30", "2027.06.01")["state"])

    def test_unreadable_version_is_unknown_not_compatible(self) -> None:
        row = compat.compare("draft-2", "2026.11.30", "2027.06.01")
        self.assertEqual("unknown", row["state"])
        self.assertIn("读不出来", row["reason"])

    def test_check_lists_every_incompatible_product(self) -> None:
        report = compat.check("2026.11.30", {
            "ok": {"min": "2026.11.30", "max_exclusive": "2027.06.01"},
            "old": {"min": "2027.01.01", "max_exclusive": "2028.01.01"},
            "future": {"min": "2025.01.01", "max_exclusive": "2026.06.01"},
        })
        self.assertEqual(["future", "old"], report["incompatible"])
        self.assertFalse(report["all_compatible"])
        self.assertEqual("compatible", report["products"]["ok"]["state"])

    def test_boundary_says_what_the_declaration_does_not_prove(self) -> None:
        row = compat.compare("2026.11.30", "2026.11.30", "2027.06.01")
        self.assertIn("不证明", row["boundary"])


class ProductVersionPinningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.product_files = {name: path for name, path in PRODUCT_FILES.items() if path.is_file()}
        if not self.product_files:
            self.skipTest("产品仓库不在，跨产品版本声明不可达")

    def test_every_product_declares_a_range_and_current_pack_fits_it(self) -> None:
        version = pack_version()
        self.assertRegex(version, r"^\d{4}\.\d{2}\.\d{2}$")
        missing = [name for name, path in self.product_files.items()
                   if declared_range(path) is None]
        self.assertEqual([], missing,
                         "产品没有声明 KNOWLEDGE_PACK_RANGE：%s" % ", ".join(missing))
        declared = {name: declared_range(path) for name, path in self.product_files.items()}
        report = compat.check(version, declared)
        self.assertEqual([], report["incompatible"],
                         "当前知识包 %s 已不在产品声明区间内，产品需要重新验证并更新声明：%s"
                         % (version, json.dumps(declared, ensure_ascii=False)))

    def test_declared_ranges_agree_on_a_shared_current_window(self) -> None:
        declared = {name: declared_range(path) for name, path in self.product_files.items()}
        declared = {name: value for name, value in declared.items() if value}
        self.assertTrue(declared)
        versions = {tuple(sorted(value.items())) for value in declared.values()}
        # 允许不同，但当前窗口必须对同一版包给出一致结论；不一致要写清理由再放宽。
        self.assertEqual(1, len(versions),
                         "各产品声明的包版本区间不一致：%s"
                         % json.dumps(declared, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
