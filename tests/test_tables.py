from __future__ import annotations

import unittest

from ovo_content import tables

HEAD = "| 公司 | 产品 | 说明 |\n|---|---|---|\n"
ROWS = "| 优必选 | U1 | 仿生人形 |\n| 松延动力 | Hobbs | 仿生人头 |\n| SomniaLab | 仿生陪伴 | 初创 |\n"


class OrganisationTableTest(unittest.TestCase):
    def test_org_table_without_role_is_flagged(self):
        text = HEAD + ROWS
        result = tables.review_markdown(text)
        codes = {row["code"] for row in result["findings"]}
        self.assertIn("table_role_missing", codes)
        self.assertIn("table_source_missing", codes)
        self.assertEqual("PASS_WITH_GAP", result["verdict"])

    def test_role_and_source_columns_clear_the_warning(self):
        text = ("| 公司 | 角色 | 官网 |\n|---|---|---|\n"
                "| 优必选 | 竞品 | https://ubtrobot.com |\n"
                "| 松延动力 | 供应商 | https://example.com |\n"
                "| SomniaLab | 研究标的 | https://example.com/2 |\n")
        result = tables.review_markdown(text)
        self.assertEqual([], result["findings"])

    def test_unknown_role_value_is_named(self):
        text = ("| 公司 | 角色 | 来源 |\n|---|---|---|\n"
                "| 优必选 | 大客户 | 财报 |\n"
                "| 松延动力 | 供应商 | 官网 |\n"
                "| SomniaLab | 潜在客户 | 媒体 |\n")
        result = tables.review_markdown(text)
        item = [row for row in result["findings"] if row["code"] == "table_role_unknown"]
        self.assertEqual(1, len(item), result["findings"])
        self.assertIn("大客户", item[0]["detail"])

    def test_a_long_list_of_bad_roles_is_counted_in_full_and_shown_in_part(self):
        """展示可以截断，结论里的数字不行。

        这张表 8 行角色全写错。缺陷是「先截成 5 行，再拿 5 去报数」——报告说
        「有 5 行」而实际 8 行，读者按 5 行去改会漏。数字用全量，列表只显示前
        5 个并加「等」。
        """
        rows = "".join("| 公司%d | 大客户 | 财报 |\n" % number
                       for number in range(1, 9))
        text = "| 公司 | 角色 | 来源 |\n|---|---|---|\n" + rows
        result = tables.review_markdown(text)
        item = [row for row in result["findings"]
                if row["code"] == "table_role_unknown"][0]
        self.assertIn("8 行", item["detail"])
        self.assertIn("等", item["detail"])
        self.assertEqual(8, len(item["rows"]), "机器可读的行必须是全量")

    def test_small_table_and_non_org_table_are_left_alone(self):
        small = HEAD + "| 优必选 | U1 | 仿生 |\n"
        self.assertEqual([], tables.review_markdown(small)["findings"])
        metrics = ("| 指标 | 2025 | 2026 |\n|---|---|---|\n"
                   "| 收入 | 10 | 12 |\n| 毛利 | 3 | 4 |\n| 净利 | 1 | 2 |\n")
        self.assertEqual([], tables.review_markdown(metrics)["findings"])
