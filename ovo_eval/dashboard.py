"""Multi-experiment static dashboard.

The dashboard aggregates metrics that already exist. It does not rerun
anything and does not fill missing measurements with defaults.
"""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _percent(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "%.1f%%" % (value * 100)
    return _escape(value)


def _rate(entry: Optional[Dict[str, Any]]) -> str:
    if not entry or entry.get("rate") is None:
        return "—"
    return "%s (%d/%d)" % (_percent(entry["rate"]), entry.get("successes", 0),
                           entry.get("total", 0))


def build(entries: List[Dict[str, Any]], title: str = "OVO Eval Dashboard") -> str:
    rows = []
    cards = []
    for entry in entries:
        metrics = entry.get("metrics") or {}
        label = entry.get("label") or entry.get("experiment_id") or "experiment"
        scope = metrics.get("scope") or {}
        cards.append(
            "<div class=\"card\"><div class=\"label\">%s</div>"
            "<div class=\"value\">%s</div><div class=\"muted\">%d started · %d runs</div></div>"
            % (_escape(label), _percent((metrics.get("eadr") or {}).get("rate"))
               if metrics.get("eadr") else "—", scope.get("started", 0), scope.get("runs", 0)))
        rows.append([
            _escape(label), str(scope.get("runs", 0)), str(scope.get("started", 0)),
            _rate(metrics.get("service")),
            _rate(metrics.get("eadr")),
            _escape(metrics.get("delta_eadr") if metrics.get("delta_eadr") is not None else "—"),
            str((metrics.get("guardrails") or {}).get("failed_gates", 0)),
            _maturity(metrics.get("maturity") or {}),
        ])
    table = "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
        "".join("<th>%s</th>" % _escape(item) for item in
                ("实验", "运行", "已开始", "服务成功率", "EADR", "ΔEADR", "失败门禁", "成熟度")),
        "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % cell for cell in row)
                for row in rows),
    )
    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{title}</title>
<style>
body {{ font: 14px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       margin: 0; padding: 32px; background: #f7f7f8; color: #1d1d1f; }}
main {{ max-width: 1180px; margin: 0 auto; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
          gap: 12px; margin: 24px 0; }}
.card {{ background: #fff; border: 1px solid #e3e3e6; border-radius: 10px; padding: 14px 16px; }}
.card .label {{ color: #6b6b70; font-size: 12px; }}
.card .value {{ font-size: 22px; font-weight: 600; margin-top: 4px; }}
.muted {{ color: #6b6b70; font-size: 12px; }}
table {{ width: 100%; border-collapse: collapse; background: #fff;
         border: 1px solid #e3e3e6; }}
th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #ececef; }}
th {{ background: #fafafa; font-size: 12px; color: #4a4a4f; }}
footer {{ margin-top: 32px; color: #6b6b70; font-size: 12px; }}
</style></head><body><main>
<h1>{title}</h1>
<div class="muted">generated {generated}</div>
<div class="cards">{cards}</div>
{table}
<footer>跨实验只比较自主交付率与安全指标；领域质量分数保留各自语义，不做平均总分。</footer>
</main></body></html>
""".format(title=_escape(title), generated=_escape(
        datetime.now().astimezone().isoformat(timespec="seconds")),
        cards="".join(cards), table=table)


def _maturity(entries: Dict[str, Any]) -> str:
    if not entries:
        return "—"
    return ", ".join("%s:%s" % (key, value.get("level"))
                     for key, value in sorted(entries.items()))


def write(entries: List[Dict[str, Any]], path: Path,
          title: str = "OVO Eval Dashboard") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build(entries, title), encoding="utf-8")
    return path


__all__ = ["build", "write"]
