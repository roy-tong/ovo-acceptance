#!/usr/bin/env python3
"""Generate valid/invalid checker self-tests for every public case.

The valid fixture is built from the case's own deterministic checks, so it is
a checker fixture, not a professional answer. The invalid fixture is empty:
at least one check must reject it. Existing hand-written fixtures are kept.
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "benchmarks" / "cases"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def split_pointer(pointer: str) -> List[str]:
    return [part.replace("~1", "/").replace("~0", "~")
            for part in pointer.lstrip("/").split("/") if part]


def set_pointer(doc: Dict[str, Any], pointer: str, value: Any) -> None:
    parts = split_pointer(pointer)
    if not parts:
        return
    current: Any = doc
    for part in parts[:-1]:
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current.setdefault(part, {})
    last = parts[-1]
    if isinstance(current, list):
        current[int(last)] = value
    else:
        current[last] = value


def get_pointer(doc: Dict[str, Any], pointer: str) -> Tuple[bool, Any]:
    current: Any = doc
    for part in split_pointer(pointer):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return False, None
        else:
            return False, None
    return True, current


def make_array(length: int, fields: List[str]) -> List[Dict[str, Any]]:
    return [{field: "fixture" for field in fields} for _ in range(max(length, 1))]


def write_zip(path: Path, entries: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for entry in entries:
            archive.writestr(entry, "<fixture/>")


def write_pptx(path: Path, slides: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<presentation/>")
        for index in range(1, slides + 1):
            archive.writestr("ppt/slides/slide%d.xml" % index,
                             "<sld><txBody>%d</txBody></sld>" % index)


def build_valid(case_dir: Path, checks: List[Dict[str, Any]]) -> Optional[str]:
    workspace = case_dir / "selftest" / "valid"
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True)
    inputs = case_dir / "inputs"
    if inputs.is_dir():
        shutil.copytree(inputs, workspace / "inputs")
    docs: Dict[str, Dict[str, Any]] = {}
    texts: Dict[str, str] = {}
    arrays: Dict[str, Tuple[str, int, List[str]]] = {}
    for check in checks:
        path = str(check.get("path") or "")
        if not path:
            continue
        check_type = str(check.get("type") or "")
        target = workspace / path
        if check_type == "file_exists":
            if path.endswith(".json"):
                docs.setdefault(path, {})
            elif path.endswith((".md", ".txt")):
                texts.setdefault(path, "")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
        elif check_type == "file_min_bytes":
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"x" * int(check.get("minimum") or 0))
        elif check_type in ("text_contains_all", "text_forbidden", "text_min_chars",
                            "text_max_chars", "markdown_min_sections",
                            "citations_subset", "citations_subset_corpus"):
            if path.endswith(".json"):
                docs.setdefault(path, {})
                if check_type == "text_contains_all":
                    docs[path].setdefault("_selftest_values", []).extend(
                        str(item) for item in check.get("values") or [])
            else:
                texts.setdefault(path, "")
                if check_type == "text_contains_all":
                    texts[path] += "\n" + "\n".join(
                        str(item) for item in check.get("values") or [])
                elif check_type == "markdown_min_sections":
                    count = int(check.get("minimum") or 0)
                    texts[path] += "\n" + "\n".join(
                        "# Section %d" % index for index in range(1, count + 1))
        elif check_type in ("json_pointer_exists", "json_pointer_equals",
                            "json_array_min_items", "json_number_close",
                            "json_array_items_have_fields",
                            "json_source_ids_in_corpus"):
            docs.setdefault(path, {})
            pointer = str(check.get("pointer") or "/")
            if check_type == "json_pointer_exists":
                found, _ = get_pointer(docs[path], pointer)
                if not found:
                    set_pointer(docs[path], pointer, None)
            elif check_type == "json_pointer_equals":
                set_pointer(docs[path], pointer, check.get("expected"))
            elif check_type == "json_array_min_items":
                minimum = int(check.get("minimum") or 0)
                found, value = get_pointer(docs[path], pointer)
                if not found or not isinstance(value, list):
                    set_pointer(docs[path], pointer, [{} for _ in range(max(minimum, 1))])
                elif len(value) < minimum:
                    value.extend({} for _ in range(minimum - len(value)))
            elif check_type == "json_number_close":
                set_pointer(docs[path], pointer, check.get("expected"))
            elif check_type == "json_array_items_have_fields":
                fields = [str(item) for item in check.get("required_fields") or []]
                found, value = get_pointer(docs[path], pointer)
                if not found or not isinstance(value, list):
                    set_pointer(docs[path], pointer, make_array(1, fields))
                else:
                    for item in value:
                        if isinstance(item, dict):
                            for field in fields:
                                item.setdefault(field, "fixture")
            elif check_type == "json_source_ids_in_corpus":
                corpus_path = workspace / str(check.get("corpus_path") or "inputs/corpus.jsonl")
                source_id = None
                expected_domain = str(check.get("expected_domain") or "")
                if corpus_path.is_file():
                    rows = [json.loads(line) for line in corpus_path.read_text(
                        encoding="utf-8").splitlines() if line.strip()]
                    chosen = next((row for row in rows
                                   if not expected_domain
                                   or row.get("domain") == expected_domain), None)
                    if chosen is None and rows:
                        chosen = rows[0]
                    if chosen:
                        source_id = chosen.get("record_id")
                minimum = 5
                found, value = get_pointer(docs[path], pointer)
                if isinstance(value, list) and value:
                    minimum = len(value)
                set_pointer(docs[path], pointer,
                            [{"source_ids": [source_id] if source_id else ["fixture"]}
                             for _ in range(minimum)])
        elif check_type == "csv_row_count_min":
            minimum = int(check.get("minimum") or 0)
            rows = ["col"] + ["value"] * minimum
            texts[path] = "\n".join(rows) + "\n"
        elif check_type == "zip_contains":
            write_zip(target, [str(item) for item in check.get("entries") or []])
        elif check_type == "pptx_min_slides":
            write_pptx(target, int(check.get("minimum") or 0))
        elif check_type == "file_hash_equals":
            return "file_hash_equals is not generatable: %s" % check.get("check_id")
    # Write JSON docs with filler / required values, then text files.
    for path, doc in docs.items():
        raw = json.dumps(doc, ensure_ascii=False)
        required = []
        minimum = 0
        maximum = None
        forbidden = []
        for check in checks:
            if check.get("path") != path:
                continue
            if check.get("type") == "text_contains_all":
                required.extend(str(item) for item in check.get("values") or [])
            if check.get("type") == "text_min_chars":
                minimum = max(minimum, int(check.get("minimum") or 0))
            if check.get("type") == "text_forbidden":
                forbidden.extend(str(item) for item in check.get("values") or [])
        required.extend(str(item) for item in doc.pop("_selftest_values", []) or [])
        filler = " | ".join(required)
        if len(raw) + len(filler) < minimum:
            filler += "x" * (minimum - len(raw) - len(filler))
        doc["_selftest"] = filler
        serialized = json.dumps(doc, ensure_ascii=False, indent=2)
        if any(item in serialized for item in forbidden):
            return "forbidden value collides in JSON: %s" % path
        write_text(workspace / path, serialized + "\n")
    for path, text in texts.items():
        required: List[str] = []
        minimum = 0
        maximum = None
        forbidden: List[str] = []
        for check in checks:
            if check.get("path") != path:
                continue
            if check.get("type") == "text_contains_all":
                required.extend(str(item) for item in check.get("values") or [])
            elif check.get("type") == "text_min_chars":
                minimum = max(minimum, int(check.get("minimum") or 0))
            elif check.get("type") == "text_max_chars":
                maximum = int(check.get("maximum") or 0)
            elif check.get("type") == "text_forbidden":
                forbidden.extend(str(item) for item in check.get("values") or [])
        body = text + "\n" + "\n".join(required)
        if len(body) < minimum:
            body += "x" * (minimum - len(body))
        if maximum is not None and len(body) > maximum:
            body = body[:maximum]
        if any(item in body for item in forbidden):
            return "forbidden value collides in text: %s" % path
        write_text(workspace / path, body + "\n")
    # Empty invalid workspace.
    invalid = case_dir / "selftest" / "invalid"
    if invalid.exists():
        shutil.rmtree(invalid)
    invalid.mkdir(parents=True)
    return None


def main() -> None:
    generated = skipped = failed = 0
    for case_path in sorted(CASES.glob("*/case.json")):
        case_dir = case_path.parent
        case = json.loads(case_path.read_text(encoding="utf-8"))
        checks_path = case_dir / str(case.get("checks_ref"))
        checks = json.loads(checks_path.read_text(encoding="utf-8")).get("checks") or []
        if (case_dir / "selftest" / "valid").is_dir() and (
                case_dir / "selftest" / "invalid").is_dir():
            skipped += 1
            continue
        problem = build_valid(case_dir, checks)
        if problem:
            print("SKIP", case["case_id"], problem, flush=True)
            failed += 1
            continue
        generated += 1
    print("generated %d, kept %d, skipped %d" % (generated, skipped, failed))


if __name__ == "__main__":
    main()
