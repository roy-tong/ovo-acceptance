#!/usr/bin/env python3
"""Declare deliberate cross-scenario prompt reuse.

The audit treats identical prompts across scenarios as an ambiguity unless
the case explains why the same real request legitimately covers two scenarios.
Run after ``build_real_requests.py``, ``build_public_qa_cases.py`` and
``build_coverage_cases.py``.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "benchmarks" / "cases"

FAMILIES = {
    "A-S11-CASE-401": ("A4-PROTOTYPE-OBSERVATION",
                       "同一真实任务覆盖概念验证与原型验证两个相邻场景"),
    "A-S13-CASE-401": ("A4-PROTOTYPE-OBSERVATION",
                       "同一真实任务覆盖概念验证与原型验证两个相邻场景"),
    "F-S03-CASE-201": ("UI-GTM-014",
                       "同一多平台内容任务覆盖选题研究、持续内容与 Voice 重生成"),
    "F-S10-CASE-201": ("UI-GTM-014",
                       "同一多平台内容任务覆盖选题研究、持续内容与 Voice 重生成"),
    "LAB-S07-CASE-401": ("UI-GTM-014",
                        "同一多平台内容任务覆盖选题研究、持续内容与 Voice 重生成"),
    "F-S07-CASE-201": ("X-AM-CONTENT-DISTRIBUTION",
                       "同一多平台分发任务覆盖产品内适配与跨产品营销"),
    "LAB-S04-CASE-401": ("X-AM-CONTENT-DISTRIBUTION",
                        "同一多平台分发任务覆盖产品内适配与跨产品营销"),
    "F-S09-CASE-201": ("X-AGENT-NATIVE-NARRATIVE",
                       "同一真实叙事/官网任务覆盖报告资产与跨产品研究到内容"),
    "LAB-S02-CASE-401": ("X-AGENT-NATIVE-NARRATIVE",
                        "同一真实叙事/官网任务覆盖报告资产与跨产品研究到内容"),
    "V-S04-CASE-101": ("VER-BILLING-ANOMALY-TEMPLATE",
                       "同一账单/异常模板在不同期间和场景下的变体"),
    "V-S05-CASE-102": ("VER-BILLING-ANOMALY-TEMPLATE",
                       "同一账单/异常模板在不同期间和场景下的变体"),
    "V-S07-CASE-101": ("VER-BILLING-ANOMALY-TEMPLATE",
                       "同一账单/异常模板在不同期间和场景下的变体"),
    "V-S07-CASE-102": ("VER-BILLING-ANOMALY-TEMPLATE",
                       "同一账单/异常模板在不同期间和场景下的变体"),
    "V-S09-CASE-101": ("VER-BILLING-ANOMALY-TEMPLATE",
                       "同一账单/异常模板在不同期间和场景下的变体"),
    "V-S11-CASE-101": ("VER-COMPARE-TEMPLATE",
                       "同一工具/模型比较模板在普通与泛化场景下的变体"),
    "V-S11-CASE-102": ("VER-COMPARE-TEMPLATE",
                       "同一工具/模型比较模板在普通与泛化场景下的变体"),
    "V-S13-CASE-101": ("VER-COMPARE-TEMPLATE",
                       "同一工具/模型比较模板在普通与泛化场景下的变体"),
    "V-S03-CASE-601": ("VER-PUBLIC-COVERAGE",
                       "同一账单/成本场景模板在费用归集、任务经济性与模型组合三个场景"),
    "V-S10-CASE-601": ("VER-PUBLIC-COVERAGE",
                       "同一账单/成本场景模板在费用归集、任务经济性与模型组合三个场景"),
    "V-S12-CASE-601": ("VER-PUBLIC-COVERAGE",
                       "同一账单/成本场景模板在费用归集、任务经济性与模型组合三个场景"),
}


def main() -> None:
    updated = 0
    for case_id, (family, reason) in FAMILIES.items():
        path = CASES / case_id / "case.json"
        if not path.is_file():
            print("missing", case_id)
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["prompt_family"] = family
        doc["reuse_reason"] = reason
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        updated += 1
    print("tagged %d cases" % updated)


if __name__ == "__main__":
    main()
