#!/usr/bin/env python3
"""Repair evaluation data governance issues.

* split request ids that are reused by different tasks;
* fill a generic license for StackOverflow rows that lost it;
* redact absolute local paths and email addresses from cases and datasets;
* recompute corpus manifests and the dataset catalog hashes.

Run ``--dry-run`` first. The script is idempotent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
DATASETS = BENCH / "datasets"
TEXT_SUFFIXES = {".json", ".jsonl", ".md", ".txt", ".csv"}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PATH_PATTERNS = (
    ("/Users/tongxiarui/Documents/AI 工作台/01-商业项目/ovo family/", "<family>/"),
    ("/private/", "<private>/"),
)
HOME_PATH = re.compile(r"/(?:Users|home)/[^/\s]+/")
WINDOWS_HOME = re.compile(r"[A-Za-z]:\\\\Users\\\\[^\\\\\s]+\\\\")
GENERIC_LICENSE = "CC BY-SA (version at source_url)"
PROMPT_FAMILIES = {
    "V-S04-CASE-101": ("verovo-anomaly-diagnosis",
                       "same bill audit task reused for anomaly and retry-storm scenarios"),
    "V-S05-CASE-102": ("verovo-anomaly-diagnosis",
                       "same bill audit task reused for anomaly and retry-storm scenarios"),
    "V-S07-CASE-101": ("verovo-billing-verification",
                       "same bill audit task reused for billing verification and period settlement"),
    "V-S07-CASE-102": ("verovo-billing-verification",
                       "same bill audit task reused for billing verification and period settlement"),
    "V-S09-CASE-101": ("verovo-billing-verification",
                       "same bill audit task reused for billing verification and period settlement"),
    "V-S11-CASE-101": ("verovo-tool-comparison",
                       "same cost comparison task reused for tool and agent comparison"),
    "V-S11-CASE-102": ("verovo-tool-comparison",
                       "same cost comparison task reused for tool and agent comparison"),
    "V-S13-CASE-101": ("verovo-tool-comparison",
                       "same cost comparison task reused for tool and agent comparison"),
}


def _redact_string(value: str) -> str:
    for old, new in PATH_PATTERNS:
        value = value.replace(old, new)
    value = WINDOWS_HOME.sub("<home>\\\\", value)
    value = EMAIL.sub("<email>", value)
    return value


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_string(value)
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    return value


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                    encoding="utf-8")


def _sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def split_request_ids() -> Dict[str, Any]:
    path = DATASETS / "real-requests" / "requests.jsonl"
    requests = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()]
    groups = defaultdict(list)
    for index, row in enumerate(requests):
        groups[str(row.get("request_id"))].append(index)
    rename = {}
    for request_id, indexes in groups.items():
        if len(indexes) < 2:
            continue
        source_refs = {str(requests[index].get("source_ref")) for index in indexes}
        if len(source_refs) < 2:
            continue
        for offset, index in enumerate(indexes[1:], start=2):
            new_id = "%s-%02d" % (request_id, offset)
            rename[(request_id, str(requests[index].get("source_ref")))] = new_id
            requests[index]["request_id"] = new_id
    if not rename:
        return {"renamed": 0}
    _write_jsonl(path, requests)
    answers_path = DATASETS / "real-requests" / "answers.jsonl"
    if answers_path.is_file():
        answers = [json.loads(line) for line in
                   answers_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for row in answers:
            key = (str(row.get("request_id")), str(row.get("source_ref")))
            if key in rename:
                row["request_id"] = rename[key]
        _write_jsonl(answers_path, answers)
    needs_path = DATASETS / "real-requests" / "needs.jsonl"
    if needs_path.is_file():
        needs = [json.loads(line) for line in
                 needs_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        new_by_old = defaultdict(list)
        for (old_id, _source), new_id in rename.items():
            new_by_old[old_id].append(new_id)
        for row in needs:
            seen = defaultdict(int)
            updated = []
            for request_id in row.get("request_ids") or []:
                index = seen[request_id]
                seen[request_id] += 1
                if index and new_by_old.get(request_id):
                    updated.append(new_by_old[request_id].pop(0))
                else:
                    updated.append(request_id)
            row["request_ids"] = updated
        _write_jsonl(needs_path, needs)
    # Case-side request copies that use a renamed private_intent row.
    for case_path in (BENCH / "cases").glob("*/inputs/request.json"):
        doc = json.loads(case_path.read_text(encoding="utf-8"))
        key = (str(doc.get("request_id")), str(doc.get("source_ref")))
        if key in rename:
            doc["request_id"] = rename[key]
            _write_json(case_path, doc)
    return {"renamed": len(rename), "ids": sorted(rename.values())}


def fill_licenses() -> Dict[str, Any]:
    path = DATASETS / "real-requests" / "public-qa.jsonl"
    if not path.is_file():
        return {"filled": 0}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    filled = 0
    for row in rows:
        if row.get("source_type") == "stackoverflow" and not str(row.get("license") or "").strip():
            row["license"] = GENERIC_LICENSE
            filled += 1
    if filled:
        _write_jsonl(path, rows)
    return {"filled": filled}


def redact_files() -> Dict[str, Any]:
    changed = []
    for base in (BENCH / "cases", DATASETS):
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            if "manifest.json" in path.parts or path.name == "catalog.json":
                continue
            if path.suffix == ".jsonl":
                rows = [json.loads(line) for line in
                        path.read_text(encoding="utf-8").splitlines() if line.strip()]
                redacted = [_redact(row) for row in rows]
                for row in redacted:
                    if "text_hash" in row:
                        row["text_hash"] = "sha256:" + hashlib.sha256(
                            str(row.get("text") or "").encode("utf-8")).hexdigest()
                        row["text_hash_algorithm"] = "sha256(text)"
                if redacted != rows:
                    _write_jsonl(path, redacted)
                    changed.append(str(path))
            elif path.suffix == ".json":
                payload = json.loads(path.read_text(encoding="utf-8"))
                redacted = _redact(payload)
                if redacted != payload:
                    _write_json(path, redacted)
                    changed.append(str(path))
            else:
                text = path.read_text(encoding="utf-8", errors="replace")
                redacted = _redact_string(text)
                if redacted != text:
                    path.write_text(redacted, encoding="utf-8")
                    changed.append(str(path))
    return {"changed": len(changed), "files": changed[:20]}


def backfill_source_refs(private_root: Path | None = None) -> Dict[str, Any]:
    filled = []
    roots = [BENCH / "cases"]
    if private_root is not None:
        roots.append(Path(private_root) / "cases")
    for root in roots:
        for case_path in sorted(root.glob("*/case.json")):
            doc = json.loads(case_path.read_text(encoding="utf-8"))
            if doc.get("input_class") not in ("public_corpus", "private_case", "real_authorized"):
                continue
            if doc.get("source_refs"):
                continue
            request_path = case_path.parent / "inputs" / "request.json"
            if request_path.is_file():
                request = json.loads(request_path.read_text(encoding="utf-8"))
                doc["source_refs"] = [request.get("request_id") or "inputs/request.json"]
                doc["source_type"] = request.get("source_type") or doc.get("input_class")
            elif (case_path.parent / "inputs" / "corpus.jsonl").is_file():
                doc["source_refs"] = ["inputs/corpus.jsonl"]
                doc["source_type"] = "public_corpus"
            elif (case_path.parent / "inputs" / "source.md").is_file():
                doc["source_refs"] = ["inputs/source.md"]
                doc["source_type"] = "public_corpus"
            else:
                continue
            _write_json(case_path, doc)
            filled.append(str(doc.get("case_id")))
    return {"filled": len(filled), "cases": filled[:20]}


def annotate_prompt_families() -> Dict[str, Any]:
    updated = []
    for case_id, (family, reason) in PROMPT_FAMILIES.items():
        path = BENCH / "cases" / case_id / "case.json"
        if not path.is_file():
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("prompt_family") == family and doc.get("reuse_reason") == reason:
            continue
        doc["prompt_family"] = family
        doc["reuse_reason"] = reason
        _write_json(path, doc)
        updated.append(case_id)
    return {"updated": len(updated), "cases": updated}


def refresh_manifests() -> Dict[str, Any]:
    updated = []
    manifests = {}
    for manifest_path in sorted(DATASETS.glob("*/manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        ref = str(manifest.get("corpus_ref") or "")
        corpus_path = (ROOT / ref) if ref.startswith("benchmarks/") else (
            manifest_path.parent / (ref or "corpus.jsonl"))
        if not corpus_path.is_file():
            continue
        rows = [line for line in corpus_path.read_text(encoding="utf-8").splitlines()
                if line.strip()]
        manifest["record_count"] = len(rows)
        manifest["sha256"] = _sha256(corpus_path)
        _write_json(manifest_path, manifest)
        manifests[manifest.get("dataset_id")] = {
            "record_count": manifest["record_count"], "sha256": manifest["sha256"],
            "corpus_ref": ref}
        updated.append(str(manifest_path))
    catalog_path = DATASETS / "catalog.json"
    if catalog_path.is_file():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for entry in catalog.get("datasets") or []:
            data = manifests.get(entry.get("dataset_id"))
            if data:
                entry["record_count"] = data["record_count"]
                entry["sha256"] = data["sha256"]
        _write_json(catalog_path, catalog)
    return {"updated": len(updated), "manifests": updated}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--private-root", default="",
                        help="optional private root containing cases/ and rubrics/")
    args = parser.parse_args()
    if args.dry_run:
        # Dry-run reports what would be touched without writing.
        requests = [json.loads(line) for line in
                    (DATASETS / "real-requests" / "requests.jsonl").read_text(
                        encoding="utf-8").splitlines() if line.strip()]
        duplicate = len(requests) - len({row.get("request_id") for row in requests})
        abs_rows = sum(1 for row in requests
                       if re.search(r"/Users/|/home/|[A-Za-z]:\\\\", json.dumps(row)))
        email_rows = sum(1 for row in requests
                         if EMAIL.search(json.dumps(row, ensure_ascii=False)))
        qa = [json.loads(line) for line in
              (DATASETS / "real-requests" / "public-qa.jsonl").read_text(
                  encoding="utf-8").splitlines() if line.strip()]
        missing_license = sum(1 for row in qa
                              if row.get("source_type") == "stackoverflow"
                              and not row.get("license"))
        print({"duplicate_request_rows": duplicate, "absolute_path_rows": abs_rows,
               "email_rows": email_rows, "missing_license_rows": missing_license})
        return 0
    result = {"split": split_request_ids(), "licenses": fill_licenses(),
              "provenance": backfill_source_refs(
                  Path(args.private_root) if args.private_root else None),
              "prompt_families": annotate_prompt_families(),
              "redaction": redact_files(), "manifests": refresh_manifests()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
