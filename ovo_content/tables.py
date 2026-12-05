"""Review Markdown tables that list organisations: role, relationship, source.

A table of companies without a role column is a list, not an argument. The
reader cannot tell whether a row is a customer, a partner, a competitor or a
channel, so every row needs the same three things: who it is, what it is to us,
and where the claim came from.

This is a mechanical review. It cannot prove the role is correct; it only
refuses a table that never stated one.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Tuple

from ovo_acceptance.verdicts import aggregate as _aggregate

SCHEMA = "ovo.table-review/1"

#: 表头出现这些词，就按「组织清单」审：公司、组织、平台、竞品、账户……
ENTITY_HINTS = ("厂商", "公司", "组织", "平台", "机构", "竞品", "账户",
                "客户", "玩家", "供应商", "品牌", "对象")
#: 角色列的表头写法。
ROLE_HEADERS = ("角色", "身份", "关系", "定位")
#: 来源列的表头写法。
SOURCE_HEADERS = ("来源", "链接", "网址", "官网", "url", "URL", "出处")
#: 允许的角色取值；不在这里的写法会被点名，而不是静默通过。
ROLE_VALUES = ("客户", "潜在客户", "目标客户", "合作方", "合作伙伴", "渠道",
               "竞品", "供应商", "生态伙伴", "研究标的", "其他")
#: 少于这么多数据行，更像举例而不是清单，不套角色要求。
MIN_ROWS = 3

_SEPARATOR = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$")


def _cells(line: str) -> List[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.strip() for cell in body.split("|")]


def tables(text: str) -> Iterable[Tuple[int, List[str], List[List[str]]]]:
    """Yield ``(line_number, header, rows)`` for every Markdown table."""
    lines = str(text or "").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if ("|" in line and index + 1 < len(lines)
                and _SEPARATOR.match(lines[index + 1] or "")):
            header = _cells(line)
            rows: List[List[str]] = []
            cursor = index + 2
            while cursor < len(lines) and "|" in lines[cursor] and lines[cursor].strip():
                rows.append(_cells(lines[cursor]))
                cursor += 1
            yield index + 1, header, rows
            index = cursor
        else:
            index += 1


def _column(header: List[str], names: Iterable[str]) -> int:
    for position, cell in enumerate(header):
        if any(name.lower() in cell.lower() for name in names):
            return position
    return -1


def _finding(code: str, detail: str, line: int, **extra: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"code": code, "severity": "warning",
                           "detail": detail, "line": line}
    row.update(extra)
    return row


def review_markdown(text: str) -> Dict[str, Any]:
    """Return findings for organisation tables in a Markdown document."""
    findings: List[Dict[str, Any]] = []
    reviewed = 0
    for line, header, rows in tables(text):
        if len(rows) < MIN_ROWS:
            continue
        joined = " ".join(header)
        if not any(hint in joined for hint in ENTITY_HINTS):
            continue
        reviewed += 1
        role_at = _column(header, ROLE_HEADERS)
        source_at = _column(header, SOURCE_HEADERS)
        if role_at < 0:
            findings.append(_finding(
                "table_role_missing",
                "这张组织清单没有角色列：读者分不清客户、合作方、竞品和渠道；"
                "加一列「角色」，每行只填一个关系", line, columns=len(header)))
        if source_at < 0:
            findings.append(_finding(
                "table_source_missing",
                "这张组织清单没有来源/链接列：汇报时无法当场打开核对；"
                "加一列「来源」或「官网」", line, columns=len(header)))
        if role_at >= 0:
            unknown = []
            for number, row in enumerate(rows, start=1):
                value = row[role_at] if role_at < len(row) else ""
                if value and value not in ROLE_VALUES:
                    unknown.append({"row": number, "value": value[:24]})
            if unknown:
                # 只截断**展示**，不截断计数：以前先按 5 行截断再报「有 %d 行」，
                # 一张 12 行都写错角色列的表会报成「有 5 行」——审查结论自己少算，
                # 正是这个工具要防的那类错误。机器可读的 rows 保留全量。
                shown = unknown[:5]
                findings.append(_finding(
                    "table_role_unknown",
                    "角色列有 %d 行不在约定取值里：%s%s；统一成客户/合作方/竞品/渠道/供应商等固定说法"
                    % (len(unknown),
                       "、".join(row["value"] for row in shown),
                       "" if len(shown) == len(unknown) else " 等"),
                    line, rows=unknown))
    warnings = [row for row in findings if row["severity"] == "warning"]
    return {
        "schema": SCHEMA,
        "ok": True,
        "verdict": _aggregate(warnings=len(warnings)),
        "tables_reviewed": reviewed,
        "findings": findings,
        "counts": {"warning": len(warnings), "tables": reviewed},
        "boundary": "只检查角色与来源是否声明，不判断角色填得对不对；关系判断仍需人工复核",
    }


def summarize(result: Dict[str, Any]) -> str:
    counts = result.get("counts") or {}
    return "%s · %d 张组织表 · %d 条提示" % (
        result.get("verdict"), counts.get("tables", 0), counts.get("warning", 0))
