"""Document Intelligence: one parse contract with optional open-source backends.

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
OPTIONAL_BACKENDS = {
    "markitdown": "markitdown",
    "docling": "docling",
    "trafilatura": "trafilatura",
}
PDF_SUFFIXES = {".pdf"}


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


def _parse_markitdown(path: Path) -> Dict[str, Any]:
    from markitdown import MarkItDown

    result = MarkItDown().convert(str(path))
    text = str(getattr(result, "text_content", "") or "")
    if not text.strip():
        raise DocumentError("markitdown returned no text for %s" % path)
    title = str(getattr(result, "title", "") or path.stem)
    return _document(path, "markitdown", title, text)


def _parse_docling(path: Path) -> Dict[str, Any]:
    from docling.document_converter import DocumentConverter

    result = DocumentConverter().convert(str(path))
    document = getattr(result, "document", None)
    if document is None:
        raise DocumentError("docling returned no document for %s" % path)
    text = str(document.export_to_markdown())
    if not text.strip():
        raise DocumentError("docling returned no text for %s" % path)
    return _document(path, "docling", path.stem, text)


def _parse_trafilatura(path: Path, text: str) -> Dict[str, Any]:
    import trafilatura

    extracted = trafilatura.extract(
        text, include_comments=False, include_tables=True,
        favor_recall=True, output_format="txt")
    if not str(extracted or "").strip():
        raise DocumentError("trafilatura returned no article text for %s" % path)
    fallback = parse_html(text, source=path)
    return _document(path, "trafilatura", fallback["title"], str(extracted),
                     fallback["tables"])


def _choose_backend(suffix: str, installed: List[str]) -> str:
    preferences = ("docling", "markitdown") if suffix in PDF_SUFFIXES else (
        "trafilatura",) if suffix in HTML_SUFFIXES else ("markitdown", "docling")
    for name in preferences:
        if name in installed:
            return name
    return ""


def parse_web(text: str, *, source: Any = "") -> Dict[str, Any]:
    if "trafilatura" in available_backends():
        try:
            return _parse_trafilatura(Path(str(source or "web.html")), text)
        except DocumentError:
            pass
    return parse_html(text, source=source)


def parse(path: Path, *, backend: str = "auto") -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise DocumentError("file not found: %s" % path)
    backend = str(backend or "auto").lower()
    if backend != "auto" and backend not in OPTIONAL_BACKENDS:
        raise DocumentError("unknown document backend: %s" % backend)
    suffix = path.suffix.lower()
    installed = available_backends()
    if backend != "auto" and backend not in installed:
        raise DocumentError("backend %s is not installed" % backend)

    lightweight = suffix in TEXT_SUFFIXES | HTML_SUFFIXES | CSV_SUFFIXES | JSON_SUFFIXES
    if backend == "auto" and lightweight and not (
            suffix in HTML_SUFFIXES and "trafilatura" in installed):
        text = path.read_text(encoding="utf-8", errors="replace")
        if suffix in HTML_SUFFIXES:
            return parse_html(text, source=path)
        if suffix in CSV_SUFFIXES:
            return parse_csv(text, source=path)
        if suffix in JSON_SUFFIXES:
            return parse_json(text, source=path)
        return parse_text(text, source=path, title=path.stem)

    chosen = _choose_backend(suffix, installed) if backend == "auto" else backend
    if not chosen:
        raise DocumentError(
            "no parser for %s; install one of %s for binary documents"
            % (suffix or path.name, ", ".join(sorted(OPTIONAL_BACKENDS))))
    if chosen == "markitdown":
        return _parse_markitdown(path)
    if chosen == "docling":
        return _parse_docling(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        return _parse_trafilatura(path, text)
    except DocumentError:
        if backend == "auto":
            return parse_html(text, source=path)
        raise
