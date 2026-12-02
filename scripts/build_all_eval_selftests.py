#!/usr/bin/env python3
"""Generate checker self-test fixtures for every public evaluation case.

These fixtures are **not evaluation answers**. They are generated from the check
spec to prove that a checker accepts a structurally valid workspace and rejects
an empty one. The fixture is deliberately synthetic and minimal.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "benchmarks" / "cases"
FILLER = "这是用于检查器自检的合成文本，不代表真实业务结论。"


def _set_pointer(doc, pointer, value):
    parts = [part.replace("~1", "/").replace("~0", "~")
             for part in pointer.lstrip("/").split("/") if part]
    if not parts:
        return value
    current = doc
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value
    return doc


def _text_for_checks(checks, *, max_chars=None) -> str:
    headings = []
    required = []
    forbidden = []
    minimum = 0
    for check in checks:
        if check["type"] == "markdown_min_sections":
            headings = ["# 标题 %d" % (index + 1)
                        for index in range(int(check.get("minimum") or 0))]
        elif check["type"] == "text_contains_all":
            required.extend(str(value) for value in check.get("values") or [])
        elif check["type"] == "text_forbidden":
            forbidden.extend(str(value) for value in check.get("values") or [])
        elif check["type"] == "text_min_chars":
            minimum = max(minimum, int(check.get("minimum") or 0))
        elif check["type"] == "file_min_bytes":
            minimum = max(minimum, int(check.get("minimum") or 0))
    parts = list(headings)
    parts.extend(required)
    body = "\n\n".join(parts)
    for value in forbidden:
        body = body.replace(value, "【禁止项】")
    while len(body) < minimum:
        body += "\n" + FILLER
    if max_chars is not None and len(body) > max_chars:
        body = body[:max_chars]
    return body + "\n"


def _json_for_checks(checks, case_dir: Path) -> dict:
    doc = {}
    required_text = [str(value) for check in checks
                     if check["type"] == "text_contains_all"
                     for value in check.get("values") or []]
    forbidden_text = [str(value) for check in checks
                      if check["type"] == "text_forbidden"
                      for value in check.get("values") or []]
    doc["_selftest_required"] = required_text
    source_ids = []
    corpus_path = None
    expected_domain = None
    for check in checks:
        if check["type"] == "json_pointer_equals":
            _set_pointer(doc, check["pointer"], check.get("expected"))
        elif check["type"] == "json_number_close":
            _set_pointer(doc, check["pointer"], check.get("expected"))
        elif check["type"] == "json_pointer_exists":
            _set_pointer(doc, check["pointer"], [])
        elif check["type"] == "json_array_min_items":
            pointer = check["pointer"]
            existing = doc.get(pointer.lstrip("/")) if not pointer.startswith("/") else None
            count = int(check.get("minimum") or 0)
            current = doc
            parts = [part for part in pointer.lstrip("/").split("/") if part]
            for part in parts[:-1]:
                current = current.setdefault(part, {})
            if not isinstance(current.get(parts[-1]), list):
                current[parts[-1]] = []
            while len(current[parts[-1]]) < count:
                current[parts[-1]].append({"claim": "合成判断", "source_ids": source_ids})
        elif check["type"] == "json_source_ids_in_corpus":
            corpus_path = case_dir / check["corpus_path"]
            expected_domain = check.get("expected_domain")
            if corpus_path.is_file():
                rows = [json.loads(line) for line in
                        corpus_path.read_text(encoding="utf-8").splitlines() if line.strip()]
                source_ids = [row["record_id"] for row in rows
                              if not expected_domain or row.get("domain") == expected_domain]
    # second pass: items with source ids and required fields
    for check in checks:
        if check["type"] == "json_array_items_have_fields":
            pointer = check["pointer"]
            parts = [part for part in pointer.lstrip("/").split("/") if part]
            current = doc
            for part in parts[:-1]:
                current = current.setdefault(part, {})
            array = current.setdefault(parts[-1], [])
            if not array:
                array.append({"claim": "合成判断", "source_ids": source_ids})
            for item in array:
                if not isinstance(item, dict):
                    continue
                for field in check.get("required_fields") or []:
                    if field == "source_ids":
                        item[field] = list(source_ids[:1] or ["synthetic-source"])
                    elif field not in item:
                        item[field] = "合成内容"
        if check["type"] == "json_source_ids_in_corpus":
            pointer = check["pointer"]
            parts = [part for part in pointer.lstrip("/").split("/") if part]
            current = doc
            for part in parts[:-1]:
                current = current.setdefault(part, {})
            array = current.setdefault(parts[-1], [])
            while len(array) < 5:
                array.append({"claim": "合成判断", "source_ids": []})
            for index, item in enumerate(array):
                if isinstance(item, dict) and source_ids:
                    item["source_ids"] = [source_ids[index % len(source_ids)]]
    if forbidden_text:
        def scrub(value):
            if isinstance(value, str):
                for item in forbidden_text:
                    value = value.replace(item, "【禁止项】")
                return value
            if isinstance(value, list):
                return [scrub(item) for item in value]
            if isinstance(value, dict):
                return {key: scrub(item) for key, item in value.items()}
            return value
        doc = scrub(doc)
    return doc


def _zip(path: Path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for entry in entries:
            archive.writestr(entry, "<fixture/>")


def _pptx(path: Path, minimum: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<presentation/>")
        for index in range(1, minimum + 1):
            archive.writestr("ppt/slides/slide%d.xml" % index, "<sld/>")


def _write_valid(case_dir: Path, checks) -> None:
    base = case_dir / "selftest" / "valid"
    if base.exists():
        shutil.rmtree(base)
    by_path = {}
    for check in checks:
        by_path.setdefault(check.get("path"), []).append(check)
    for relative, items in by_path.items():
        target = base / relative
        types = {item["type"] for item in items}
        if types & {"json_pointer_equals", "json_pointer_exists", "json_array_min_items",
                    "json_number_close", "json_source_ids_in_corpus",
                    "json_array_items_have_fields"}:
            doc = _json_for_checks(items, case_dir)
            _write_json(target, doc)
        elif "pptx_min_slides" in types:
            _pptx(target, max(int(item.get("minimum") or 1)
                              for item in items if item["type"] == "pptx_min_slides"))
            entries = [entry for item in items if item["type"] == "zip_contains"
                       for entry in item.get("entries") or []]
            if entries:
                with zipfile.ZipFile(target, "a") as archive:
                    for entry in entries:
                        if entry not in archive.namelist():
                            archive.writestr(entry, "<fixture/>")
        elif "zip_contains" in types:
            entries = [entry for item in items for entry in item.get("entries") or []]
            _zip(target, entries)
        else:
            maximums = [int(item.get("maximum")) for item in items
                        if item["type"] == "text_max_chars"]
            text = _text_for_checks(items, max_chars=min(maximums) if maximums else None)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
    # Corpus-bound checks need the case inputs inside the self-test workspace.
    if any(item.get("corpus_path") for item in checks):
        shutil.copytree(case_dir / "inputs", base / "inputs", dirs_exist_ok=True)


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def main() -> None:
    for case_dir in sorted(CASES.iterdir()):
        if not (case_dir / "case.json").is_file():
            continue
        checks = json.loads((case_dir / json.loads(
            (case_dir / "case.json").read_text())["checks_ref"]).read_text())["checks"]
        _write_valid(case_dir, checks)
        (case_dir / "selftest" / "invalid").mkdir(parents=True, exist_ok=True)
        (case_dir / "selftest" / "invalid" / "README.md").write_text(
            "故意留空的无效工作区：没有 deliverables，确定性检查必须至少一项失败。\n",
            encoding="utf-8")
    print("self-test fixtures written for %d cases" % len(list(CASES.iterdir())))


if __name__ == "__main__":
    main()
