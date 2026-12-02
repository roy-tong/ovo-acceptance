"""Static HTML evaluation report.

No web server and no framework. Every number comes from a run record or a
metric; an absent measurement is rendered as an em dash, never filled in.
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _number(value: Any, digits: int = 2) -> str:
    if isinstance(value, bool) or value is None:
        return "—"
    if isinstance(value, (int, float)):
        return ("%." + str(digits) + "f") % value
    return _escape(value)


def _percent(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "%.1f%%" % (value * 100)
    return _escape(value)


def _rate_cell(entry: Optional[Dict[str, Any]]) -> str:
    if not entry or entry.get("rate") is None:
        return "—"
    low = entry.get("low")
    high = entry.get("high")
    interval = ""
    if low is not None and high is not None:
        interval = " <span class=\"muted\">[%.0f–%.0f%%]</span>" % (low * 100, high * 100)
    return "%s (%d/%d)%s" % (_percent(entry.get("rate")), entry.get("successes", 0),
                             entry.get("total", 0), interval)


def _table(headers: List[str], rows: List[List[Any]]) -> str:
    head = "".join("<th>%s</th>" % _escape(item) for item in headers)
    body = "".join(
        "<tr>%s</tr>" % "".join("<td>%s</td>" % cell for cell in row)
        for row in rows
    )
    return "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (head, body)


def build(metrics: Dict[str, Any], runs: Iterable[Dict[str, Any]],
          *, title: str = "OVO Eval Report",
          experiment_id: str = "") -> str:
    rows = list(runs)
    generated = datetime.now().astimezone().isoformat(timespec="seconds")
    cards = [
        ("EADR", _percent((metrics.get("eadr") or {}).get("rate"))
         if metrics.get("eadr") else "—"),
        ("Δ EADR", _number(metrics.get("delta_eadr"), 4)
         if metrics.get("delta_eadr") is not None else "—"),
        ("Service success", _rate_cell(metrics.get("service"))),
        ("Human min / accepted",
         _number((metrics.get("human_minutes") or {}).get("per_accepted_delivery"))),
        ("Failed gates", str((metrics.get("guardrails") or {}).get("failed_gates", 0))),
        ("Started runs", str((metrics.get("scope") or {}).get("started", 0))),
    ]
    card_html = "".join(
        "<div class=\"card\"><div class=\"label\">%s</div><div class=\"value\">%s</div></div>"
        % (_escape(label), value)
        for label, value in cards
    )
    arm_rows = []
    for name, entry in sorted((metrics.get("by_arm") or {}).items()):
        arm_rows.append([_escape(name), str(entry.get("started", 0)),
                         _rate_cell(entry.get("service")), _rate_cell(entry.get("eadr"))])
    product_rows = []
    for name, entry in sorted((metrics.get("by_product") or {}).items()):
        product_rows.append([_escape(name), str(entry.get("started", 0)),
                             _rate_cell(entry.get("service")), _rate_cell(entry.get("eadr"))])
    case_rows = []
    for name, entry in sorted((metrics.get("by_case") or {}).items()):
        case_rows.append([_escape(name), str(entry.get("started", 0)),
                          _rate_cell(entry.get("service")), _rate_cell(entry.get("eadr"))])
    maturity_rows = []
    for name, entry in sorted((metrics.get("maturity") or {}).items()):
        maturity_rows.append([
            _escape(name), _escape(entry.get("level")), _escape(entry.get("evidence_scope")),
            "是" if entry.get("fixture_backed") else "否",
        ])
    run_rows = []
    for run in rows:
        run_rows.append([
            _escape(run.get("run_id")), _escape(run.get("case_id")), _escape(run.get("arm")),
            _escape((run.get("host") or {}).get("name")),
            _escape(run.get("run_status")), _escape(run.get("verdict")),
            _escape(run.get("user_acceptance")), _escape(run.get("business_outcome")),
            _number((run.get("metrics") or {}).get("quality_score")),
            _number((run.get("metrics") or {}).get("human_minutes")),
            _number((run.get("metrics") or {}).get("wall_seconds"), 1),
            _escape(run.get("notes")),
        ])
    pass_k = metrics.get("pass_k") or {}
    paired = metrics.get("paired") or {}
    mcnemar = paired.get("mcnemar") or {}
    boundary = metrics.get("boundary") or ""
    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title>
<style>
:root {{ color-scheme: light; }}
body {{ font: 14px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       margin: 0; padding: 32px; color: #1d1d1f; background: #f7f7f8; }}
main {{ max-width: 1180px; margin: 0 auto; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }}
h2 {{ font-size: 18px; margin: 32px 0 10px; }}
.muted {{ color: #6b6b70; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
          gap: 12px; margin: 24px 0; }}
.card {{ background: #fff; border: 1px solid #e3e3e6; border-radius: 10px;
         padding: 14px 16px; }}
.card .label {{ color: #6b6b70; font-size: 12px; }}
.card .value {{ font-size: 22px; font-weight: 600; margin-top: 4px; }}
table {{ width: 100%; border-collapse: collapse; background: #fff;
         border: 1px solid #e3e3e6; border-radius: 8px; overflow: hidden; }}
th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #ececef;
          vertical-align: top; }}
th {{ background: #fafafa; font-weight: 600; font-size: 12px; color: #4a4a4f; }}
tr:last-child td {{ border-bottom: none; }}
.note {{ background: #fff8e6; border: 1px solid #f0dca8; padding: 12px 14px;
         border-radius: 8px; margin: 20px 0; }}
footer {{ margin-top: 36px; color: #6b6b70; font-size: 12px; }}
</style></head>
<body><main>
<h1>{title}</h1>
<div class="muted">Experiment {experiment} · generated {generated}</div>
<div class="cards">{cards}</div>
<div class="note">{boundary}</div>
<h2>按实验臂</h2>{arms}
<h2>按产品</h2>{products}
<h2>按用例</h2>{cases}
<h2>成熟度投影</h2>{maturity}
<h2>可靠性</h2>
<p>pass^k：{pass_k}；可配对组 {groups}；全部成功 {all_ok}；至少一次成功 {any_ok}。</p>
<p>配对 McNemar：匹配 {matched} 对，仅对照成功 {control_only}，仅处理成功 {treatment_only}，
精确 p = {p}。<span class="muted">描述性，不是因果结论。</span></p>
<h2>运行明细</h2>{runs}
<footer>本报告由 ovo-eval 从运行记录与评分记录生成；缺失测量保持「—」，
没有用默认值补齐。</footer>
</main></body></html>
""".format(
        title=_escape(title), experiment=_escape(experiment_id), generated=_escape(generated),
        cards=card_html, boundary=_escape(boundary),
        arms=_table(["实验臂", "已开始", "服务成功率", "EADR"], arm_rows),
        products=_table(["产品", "已开始", "服务成功率", "EADR"], product_rows),
        cases=_table(["用例", "已开始", "服务成功率", "EADR"], case_rows),
        maturity=_table(["场景", "等级", "证据范围", "合成/演示证据"], maturity_rows),
        pass_k=_escape(pass_k.get("k")), groups=pass_k.get("eligible_groups", 0),
        all_ok=pass_k.get("all_success_groups", 0),
        any_ok=pass_k.get("at_least_one_success_groups", 0),
        matched=paired.get("matched_pairs", 0),
        control_only=mcnemar.get("control_only_success", 0),
        treatment_only=mcnemar.get("treatment_only_success", 0),
        p=mcnemar.get("exact_p", "—"),
        runs=_table(["运行", "用例", "实验臂", "宿主", "状态", "判决", "用户接受",
                     "业务结果", "质量", "人工分钟", "耗时(s)", "备注"], run_rows),
    )


def write(metrics: Dict[str, Any], runs: Iterable[Dict[str, Any]],
          path: Path, *, title: str = "OVO Eval Report",
          experiment_id: str = "") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build(metrics, runs, title=title, experiment_id=experiment_id),
                    encoding="utf-8")
    return path


__all__ = ["build", "write"]
