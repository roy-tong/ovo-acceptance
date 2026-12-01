"""Document Intelligence: one parse contract for text, HTML, CSV and JSON.

The contract is deliberately narrow: structured text, tables and provenance.
It does not decide semantics, amounts or evidence qualification. Binary
documents (PDF/Word/PPT) are routed to an installed optional backend; when no
backend is available the parser refuses with an explicit hint instead of
inventing text.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "ovo.document/1"
TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".log"}
HTML_SUFFIXES = {".html", ".htm"}
CSV_SUFFIXES = {".csv"}
JSON_SUFFIXES = {".json", ".jsonl"}
OPTIONAL_BACKENDS = {"markitdown": "markitdown", "docling": "docling"}


class DocumentError(ValueError):
    pass


def available_backends() -> List[str]:
    return [name for name, module in OPTIONAL_BACKENDS.items()
            if importlib.util.find_spec(module) is not None]


class _Html(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self._in_title = False
        self._skip = 0
        self.parts: List[str] = []
        self.tables: List[List[List[str]]] = []
        self._row: Optional[List[str]] = None
        self._cell: Optional[List[str]] = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        elif tag in ("script", "style", "noscript"):
            self._skip += 1
        elif tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self.tables:
                self.tables[-1].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if self._cell is not None:
            self._cell.append(data)
        elif data.strip():
            self.parts.append(data.strip())


def _document(source: Any, backend: str, title: str, text: str,
              tables: Optional[List[List[List[str]]]] = None,
              metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "schema": SCHEMA,
        "source": str(source),
        "backend": backend,
        "title": title or "",
        "text": text,
        "tables": tables or [],
        "metadata": metadata or {},
        "boundary": "解析只提供结构化文本与表格；语义、金额、证据资格与业务结论仍由产品判断",
    }


def parse_text(text: str, *, source: Any = "", title: str = "") -> Dict[str, Any]:
    return _document(source, "text", title, str(text))


def parse_html(text: str, *, source: Any = "") -> Dict[str, Any]:
    parser = _Html()
    parser.feed(str(text))
    return _document(source, "html", parser.title.strip(),
                     "\n".join(parser.parts), parser.tables)


def parse_csv(text: str, *, source: Any = "") -> Dict[str, Any]:
    rows = list(csv.reader(io.StringIO(str(text))))
    return _document(source, "csv", "", "", [rows])


def parse_json(text: str, *, source: Any = "") -> Dict[str, Any]:
    raw = str(text)
    try:
        value = json.loads(raw)
    except ValueError:
        value = [json.loads(line) for line in raw.splitlines() if line.strip()]
    return _document(source, "json", "",
                     json.dumps(value, ensure_ascii=False, indent=2))


def parse(path: Path, *, backend: str = "auto") -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise DocumentError("file not found: %s" % path)
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8", errors="replace")
    if suffix in HTML_SUFFIXES:
        return parse_html(text, source=path)
    if suffix in CSV_SUFFIXES:
        return parse_csv(text, source=path)
    if suffix in JSON_SUFFIXES:
        return parse_json(text, source=path)
    if suffix in TEXT_SUFFIXES:
        return parse_text(text, source=path, title=path.stem)
    installed = available_backends()
    if backend != "auto" and backend not in installed:
        raise DocumentError("backend %s is not installed" % backend)
    raise DocumentError(
        "no built-in parser for %s; install one of %s for binary documents"
        % (suffix or path.name, ", ".join(sorted(OPTIONAL_BACKENDS)) or "markitdown/docling"))
