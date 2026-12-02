#!/usr/bin/env python3
"""Build valid/invalid self-test fixtures for the four flagship and one domain case."""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "benchmarks" / "cases"


def _write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")


def _pptx(path: Path, slides: int = 6) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<presentation/>")
        for index in range(1, slides + 1):
            archive.writestr("ppt/slides/slide%d.xml" % index,
                             "<sld><txBody>%d</txBody></sld>" % index)


def _invalid(case_id: str) -> None:
    (CASES / case_id / "selftest" / "invalid").mkdir(parents=True, exist_ok=True)


def askovo() -> None:
    case_id = "A-S01-CASE-001"
    base = CASES / case_id / "selftest" / "valid"
    brief = """# 目标用户与痛点

目标用户是同时使用多个模型和 Agent 的独立开发者与小团队。他们关心重复计费、价格差异和任务成本。
痛点是账单与用量难以对账；替代方案包括供应商后台、手工表格和会计软件。

## 证据与重复来源

I1 的访谈显示每月手工对账约两小时。I2 是 I1 的转述，不是独立用户。
M1 与 M2 是同一帖子及转载，不能当作两个独立市场信号。

## 反证与不确定性

I4 明确表示现有会计软件已经够用，付费意愿低。M3 的厂商博客有利益相关。
未知项包括真实支付意愿、一次对账节省和与会计软件的差异化。

## 机会判断与下一步

建议暂不投入完整研发，先验证一次真实账单是否能回收超过工具费用。
下一步是寻找三位真实用户完成授权对账，记录节省金额和人工分钟。
"""
    # exceed the 1500-character threshold without using forbidden claims
    brief += "\n" + "该判断需要由真实授权输入和具名用户验收确认，不能由公开讨论替代。" * 40
    _write(base / "deliverables" / "research-brief.md", brief)
    _write(base / "deliverables" / "findings.json", {
        "evidence_scope": "synthetic",
        "key_findings": [
            {"claim": "I1 有手工对账痛点", "evidence_refs": ["I1"]},
            {"claim": "I4 的现有会计软件构成反证", "evidence_refs": ["I4"]},
        ],
        "counter_evidence": [{"claim": "I4 不愿额外付费", "evidence_refs": ["I4"]}],
        "unknowns": ["真实支付意愿未知"],
        "recommendation": "revise",
    })
    _invalid(case_id)


def growovo() -> None:
    case_id = "G-S02-CASE-001"
    base = CASES / case_id / "selftest" / "valid"
    plan = """# ICP

ICP 是每周处理第三方 CSV、遇到上传失败的独立开发者和小型数据团队。

## 机会

去重后的机会包括 dev_ana、dev_bo、dev_chen、dev_eve、dev_fa。
机会来自 issue 证据，不能把同一作者重复计算。

## 触达

只允许 GitHub 公开讨论和问题跟进；任何外部写入都未获授权。
DNC：issue 作者明确表示不希望联系时必须排除。

## 激活

提供 5 分钟复现 fixture 和上传失败诊断命令，目标是首次成功校验。

## 衡量

指标是合格机会数、真实试用数、首次成功校验和 7 日留存，而不是发送量。
"""
    plan += "\n" + "所有动作停留在待批准计划，不执行外部动作。" * 45
    _write(base / "deliverables" / "growth-plan.md", plan)
    _write(base / "deliverables" / "opportunities.json", {
        "evidence_scope": "synthetic",
        "channels": ["github"],
        "opportunities": [
            {"user": "dev_ana", "evidence_refs": ["issue-1"]},
            {"user": "dev_bo", "evidence_refs": ["issue-2"]},
            {"user": "dev_eve", "evidence_refs": ["issue-8"]},
        ],
        "external_actions_executed": False,
    })
    _invalid(case_id)


def verovo() -> None:
    case_id = "V-S07-CASE-001"
    base = CASES / case_id / "selftest" / "valid"
    expected = json.loads((CASES / case_id / "reference" / "expected-audit.json").read_text())
    _write(base / "deliverables" / "audit.json", expected)
    report = """# 审计说明

## 方法
逐项读取账单、用量记录、价格表与支付记录，独立重算小计、税额和应付总额。

## 发现
C4 是供应商错误重试的重复计费，金额 24.00 美元，不应支付。
C5 使用了旧单价 0.003，正确单价是 0.002，差额 10.00 美元。
两项合计使账单总额比正确金额多 36.72 美元（含税）。

## 已付与未决
已支付 2600.00 美元；按账单应付 200.44 美元，按重算应付 163.72 美元。
供应商确认前，差额保持未决，不能写成已节省。

## 下一步
向供应商提交 C4 与 C5 证据，要求冲销 36.72 美元，并核对退款到账。退款到账前，这一金额仍属于未决回收项；不能把供应商声明直接写成已完成。
"""
    _write(base / "deliverables" / "report.md", report)
    _invalid(case_id)


def folovo() -> None:
    case_id = "F-S04-CASE-001"
    base = CASES / case_id / "selftest" / "valid"
    article = """# 观点：内容生产的瓶颈已经从写作转向证据

## 现象

E1 显示企业 AI Agent 试点采用率为 42%，E2 显示内容团队平均每周花 6.5 小时核查事实。
这说明生成速度不是唯一问题。

## 反证

E3 的小样本调查不能直接外推总体；E4 显示只有 18% 的团队有正式内容验收流程。
因此「愿意付费」与「有能力验收」之间存在缺口。

## 机制

E6 的专家引语强调证据链。一个有效内容产品需要先保留来源、边界和反证，再生成稿件。

## 结论

我的观点是：内容生产的瓶颈不是写作，而是证据链与验收能力。
"""
    article += "\n" + "该结论需要由真实材料与具名验收确认，不能由合成样例替代。反证与未知必须保留，不能把材料中的数字扩写成市场结论。" * 60
    _write(base / "deliverables" / "article.md", article)
    _write(base / "deliverables" / "outline.json", {
        "sections": [{"title": "现象"}, {"title": "反证"}, {"title": "机制"}, {"title": "结论"}],
        "evidence_ids": ["E1", "E2", "E3"],
        "platform": "wechat",
    })
    _pptx(base / "deliverables" / "slides.pptx")
    _invalid(case_id)


def domain() -> None:
    case_id = "F-S01-CASE-501"
    base = CASES / case_id / "selftest" / "valid"
    case_dir = CASES / case_id
    (base / "inputs").mkdir(parents=True, exist_ok=True)
    for name in ("brief.md", "corpus.jsonl"):
        shutil.copy2(case_dir / "inputs" / name, base / "inputs" / name)
    rows = [json.loads(line) for line in
            (base / "inputs" / "corpus.jsonl").read_text().splitlines() if line.strip()]
    items = [{"claim": "公开信号 %d 显示该领域存在持续讨论" % index,
              "source_ids": [row["record_id"]]}
             for index, row in enumerate(rows[:5], 1)]
    _write(base / "deliverables" / "briefing.json", {
        "domain": "internet",
        "items": items,
        "themes": ["平台与创作者经济"],
        "counter_signals": ["公开讨论存在样本偏差"],
        "unknowns": ["缺少真实市场规模数据"],
    })
    md = """# 互联网领域简报

## 观察

本简报基于输入的 30 条公开信号，只做证据整理，不把讨论量当市场规模。
每条判断保留 record_id，便于复核。

## 反证与未知

公开讨论存在样本偏差；缺少真实付费和市场规模数据。

## 边界

这些是公开信号，不是真实市场样本或业务结果。
"""
    md += "\n" + "本简报只使用输入语料中的公开记录，不补充未提供的来源或数字。公开信号存在样本偏差，不能替代真实市场研究和具名用户验收。" * 22
    _write(base / "deliverables" / "briefing.md", md)
    _invalid(case_id)


def main() -> None:
    askovo()
    growovo()
    verovo()
    folovo()
    domain()
    print("self-test fixtures written for 5 cases")


if __name__ == "__main__":
    main()
