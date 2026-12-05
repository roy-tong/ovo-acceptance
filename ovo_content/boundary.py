"""Placement policy for evidence boundaries in reports and decks.

An evidence boundary is a reading aid, not the argument. When every section
repeats "this is only a hypothesis" or "the data cannot prove X", the reader
stops seeing the conclusion. The policy here keeps one compact block at the
end of a document or deck and flags caveat language that has leaked into the
body.

The check is mechanical and deliberately blunt: it looks for a small set of
caveat phrases, a final block, and boundary pages positioned before the last
few pages. It does not judge whether a claim is true; a PASS is not a research
review.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Optional

from ovo_acceptance.verdicts import aggregate

POLICY = "content-boundary/1"

#: A boundary block is a heading plus at most four lines. Longer than this is
#: no longer a risk note; it is a second document.
MAX_BLOCK_LINES = 5
MAX_BLOCK_CHARS = 360
#: The block belongs to the closing part of the document, not the opening.
CLOSING_SHARE = 0.20
#: One boundary page per deck. Two is already a theme, not a note.
MAX_BOUNDARY_PAGES = 1
#: Visible characters allowed on a boundary page.
MAX_BOUNDARY_PAGE_CHARS = 260

BOUNDARY_HEADINGS = (
    "证据边界",
    "边界与停止条件",
    "边界声明",
    "证据与推断边界",
    "边界",
)

#: Strong caveat phrases. Generic words such as "假设" are excluded because
#: they also appear in legitimate status labels; these phrases are the ones
#: that turn a section into a disclaimer.
CAVEAT_MARKERS = (
    "不证明",
    "不能证明",
    "不等于",
    "不代表",
    "不可外推",
    "尚无采集数据",
    "证据不足",
    "缺口是什么",
    "现有证据能支持什么",
    "结论强度",
    "停止条件",
    "相关性未证明独立",
    "仍需人工复核",
    "不是已证明",
)

_HEADING_RE = re.compile(
    r"^(#{1,4})\s*(%s)\s*$" % "|".join(re.escape(item) for item in BOUNDARY_HEADINGS)
)
_ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+")
_APPENDIX_RE = re.compile(r"^(#{1,3})\s*(附录|Appendix)", re.IGNORECASE)


def _text(value: Any, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _finding(code: str, severity: str, detail: str, page: Optional[int] = None,
             **extra: Any) -> Dict[str, Any]:
    item: Dict[str, Any] = {"code": code, "severity": severity, "detail": detail}
    if page is not None:
        item["page"] = page
    item.update(extra)
    return item


def _marker_hits(text: str) -> List[Dict[str, Any]]:
    hits: List[Dict[str, Any]] = []
    for line_no, line in enumerate(str(text or "").splitlines(), start=1):
        for marker in CAVEAT_MARKERS:
            if marker in line:
                hits.append({"line": line_no, "marker": marker})
                break
    return hits


def _block_level(line: str) -> Optional[int]:
    match = _HEADING_RE.match(line.strip())
    return len(match.group(1)) if match else None


def find_boundary_block(text: str) -> Optional[Dict[str, Any]]:
    """Return the last explicit boundary block: heading, body lines, offsets."""
    lines = str(text or "").splitlines()
    start = None
    level = None
    for index, line in enumerate(lines):
        found_level = _block_level(line)
        if found_level is not None:
            start = index
            level = found_level
    if start is None or level is None:
        return None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        match = _ANY_HEADING_RE.match(lines[index].strip())
        if match and len(match.group(1)) <= level:
            end = index
            break
    block = lines[start:end]
    return {
        "heading": lines[start].strip(),
        "start_line": start + 1,
        "end_line": end,
        "line_count": len([line for line in block if line.strip()]),
        "chars": len(re.sub(r"\s", "", "".join(block))),
        "lines": block,
    }


def audit_text(text: str) -> Dict[str, Any]:
    """Audit a Markdown report: boundary block placement and caveat leakage."""
    raw = str(text or "")
    lines = raw.splitlines()
    block = find_boundary_block(raw)
    appendix_start = None
    for index, line in enumerate(lines):
        if _APPENDIX_RE.match(line.strip()):
            appendix_start = index
    findings: List[Dict[str, Any]] = []
    body_end = len(lines)
    if block:
        body_end = min(body_end, block["start_line"] - 1)
    if appendix_start is not None:
        body_end = min(body_end, appendix_start)
    body = "\n".join(lines[:body_end])
    body_chars = len(re.sub(r"\s", "", body))
    body_hits = _marker_hits(body)
    # One caveat line per ~1500 characters of body is already generous; a
    # business report should not need a disclaimer paragraph per section.
    body_limit = max(2, body_chars // 1500 + 1)

    if block:
        if block["line_count"] > MAX_BLOCK_LINES:
            findings.append(_finding(
                "boundary_block_too_long", "error",
                "证据边界块有 %d 行，超过上限 %d；只保留标题加三句以内的风险提示"
                % (block["line_count"], MAX_BLOCK_LINES),
                line=block["start_line"]))
        if block["chars"] > MAX_BLOCK_CHARS:
            findings.append(_finding(
                "boundary_block_too_long", "error",
                "证据边界块有 %d 字，超过上限 %d；压成一句话一层"
                % (block["chars"], MAX_BLOCK_CHARS),
                line=block["start_line"]))
        if lines:
            block_ratio = (block["start_line"] - 1) / max(1, len(lines))
            if len(lines) > 40 and block_ratio < 1 - CLOSING_SHARE:
                findings.append(_finding(
                    "boundary_too_early", "error",
                    "证据边界从第 %d 行（全文 %d 行）开始，落在正文前段；"
                    "边界只放在文末，不要当成开篇或章节主线"
                    % (block["start_line"], len(lines)),
                    line=block["start_line"]))
            if any(line.strip() for line in lines[block["end_line"]:]):
                findings.append(_finding(
                    "boundary_not_last", "warning",
                    "证据边界块之后还有内容；边界应放在全文最后，"
                    "附录放在它前面", line=block["start_line"]))
    elif body_hits and len(body_hits) > body_limit:
        findings.append(_finding(
            "boundary_block_missing", "warning",
            "正文出现 %d 处边界措辞，但没有文末证据边界块；边界应集中成一段，"
            "而不是散落在各节" % len(body_hits)))

    if len(body_hits) > body_limit:
        findings.append(_finding(
            "boundary_scattered", "warning",
            "正文有 %d 处边界措辞（建议上限 %d）；正文只给结论、依据和下一步，"
            "把“不证明/未验证/缺口”收进文末边界块"
            % (len(body_hits), body_limit),
            markers=[hit["marker"] for hit in body_hits[:6]]))

    errors = [item for item in findings if item["severity"] == "error"]
    warnings = [item for item in findings if item["severity"] == "warning"]
    return {
        "policy": POLICY,
        "ok": not errors,
        "verdict": aggregate(errors=len(errors), warnings=len(warnings)),
        "findings": findings,
        "counts": {"error": len(errors), "warning": len(warnings)},
        "block": block,
        "body": {
            "chars": body_chars,
            "marker_hits": len(body_hits),
            "marker_limit": body_limit,
        },
    }


def _page_text(page: Dict[str, Any]) -> str:
    parts: List[str] = []
    for key in ("title", "claim", "boundary_text", "text", "notes"):
        value = page.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value)
    for key in ("facts", "items", "steps", "milestones", "proof_points"):
        rows = page.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if isinstance(row, dict):
                for field in ("claim", "label", "name", "desc", "text", "title"):
                    value = row.get(field)
                    if isinstance(value, str) and value.strip():
                        parts.append(value)
    return "\n".join(parts)


def is_boundary_page(page: Dict[str, Any]) -> bool:
    if page.get("boundary") is True:
        return True
    title = _text(page.get("title"), 120)
    if any(title.startswith(heading) for heading in BOUNDARY_HEADINGS):
        return True
    return False


def review_pages(pages: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Audit deck pages: one boundary page, at the end, small."""
    ordered = [page for page in pages if isinstance(page, dict)]
    total = len(ordered)
    if not total:
        return []
    findings: List[Dict[str, Any]] = []
    boundary_pages: List[Dict[str, Any]] = []
    body_hits = 0
    for page in ordered:
        hits = len(_marker_hits(_page_text(page)))
        if is_boundary_page(page):
            boundary_pages.append(page)
        elif hits:
            body_hits += hits
    if len(boundary_pages) > MAX_BOUNDARY_PAGES:
        findings.append(_finding(
            "boundary_overuse", "error",
            "有 %d 页承担证据边界，超过上限 %d；边界只保留最后一页，"
            "其余页面讲结论、依据和下一步" % (len(boundary_pages), MAX_BOUNDARY_PAGES),
            pages=[page.get("index") for page in boundary_pages]))
    closing_from = max(1, total - max(1, math.ceil(total * CLOSING_SHARE)) + 1)
    for page in boundary_pages:
        index = page.get("index")
        if isinstance(index, int) and index < closing_from:
            findings.append(_finding(
                "boundary_too_early", "error",
                "第 %d 页就出现证据边界；它只应出现在最后 %d 页（本 deck 从第 %d 页起）"
                % (index, total - closing_from + 1, closing_from), index))
        chars = page.get("text_chars")
        if isinstance(chars, int) and chars > MAX_BOUNDARY_PAGE_CHARS:
            findings.append(_finding(
                "boundary_too_long", "error",
                "证据边界页有 %d 字，超过上限 %d；只写一句结论、一句边界、一句下一步"
                % (chars, MAX_BOUNDARY_PAGE_CHARS), index, chars=chars))
    body_limit = max(2, total // 6)
    if body_hits > body_limit:
        findings.append(_finding(
            "boundary_scattered", "warning",
            "正文页有 %d 处边界措辞（建议上限 %d）；不要在每一页重复"
            "“未验证/不证明/缺口”" % (body_hits, body_limit)))
    return findings


def summarize(result: Dict[str, Any]) -> str:
    counts = result.get("counts") or {}
    return "%s · %d error / %d warning" % (
        result.get("verdict", "UNKNOWN"),
        int(counts.get("error") or 0),
        int(counts.get("warning") or 0),
    )
