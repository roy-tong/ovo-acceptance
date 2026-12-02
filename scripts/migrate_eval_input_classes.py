#!/usr/bin/env python3
"""Reclassify evaluation cases by actual input provenance.

The initial corpus build labelled every non-synthetic case ``real_authorized``.
That is only true when a case has a consent or authorization reference. Public
crawled records are ``public_corpus``; user-owned private cases are
``private_case`` and must be private. The migration is idempotent and only
touches cases that still say ``real_authorized``.

Usage:
    python3 scripts/migrate_eval_input_classes.py --dry-run
    python3 scripts/migrate_eval_input_classes.py
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


def load_requests() -> dict:
    path = BENCH / "datasets" / "real-requests" / "requests.jsonl"
    by_id = {}
    if not path.is_file():
        return by_id
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        by_id.setdefault(row.get("request_id"), []).append(row)
    return by_id


def classify(case_dir: Path, requests: dict) -> dict:
    request_path = case_dir / "inputs" / "request.json"
    if request_path.is_file():
        request = json.loads(request_path.read_text(encoding="utf-8"))
        request_id = request.get("request_id")
        candidates = requests.get(request_id) or []
        source = None
        for row in candidates:
            if row.get("source_ref") == request.get("source_ref"):
                source = row
                break
        if source is None and candidates:
            source = candidates[0]
        source_type = (source or {}).get("source_type") or request.get("source_type")
        if source_type in ("stackoverflow", "ask_hn"):
            input_class = "public_corpus"
        elif source_type in ("private_case", "private_intent"):
            input_class = "private_case"
        elif str(request.get("source_ref") or "").startswith("http"):
            input_class = "public_corpus"
        else:
            input_class = "private_case"
        return {
            "input_class": input_class,
            "source_refs": [request_id] if request_id else [],
            "source_type": source_type or "unknown",
        }
    corpus = case_dir / "inputs" / "corpus.jsonl"
    if corpus.is_file():
        return {"input_class": "public_corpus",
                "source_refs": ["inputs/corpus.jsonl"],
                "source_type": "public_corpus"}
    notes = case_dir / "inputs" / "source-notes.md"
    if notes.is_file():
        return {"input_class": "public_corpus",
                "source_refs": ["inputs/source-notes.md"],
                "source_type": "public_corpus"}
    return {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    requests = load_requests()
    counts = Counter()
    unresolved = []
    for case_path in sorted((BENCH / "cases").glob("*/case.json")):
        doc = json.loads(case_path.read_text(encoding="utf-8"))
        if doc.get("input_class") != "real_authorized":
            counts["already_classified"] += 1
            continue
        if doc.get("authorization_refs") or doc.get("consent_ref"):
            counts["keeps_real_authorized"] += 1
            continue
        result = classify(case_path.parent, requests)
        if not result:
            unresolved.append(doc.get("case_id"))
            counts["unresolved"] += 1
            continue
        doc["input_class"] = result["input_class"]
        doc["source_refs"] = result["source_refs"]
        doc["source_type"] = result["source_type"]
        if result["input_class"] == "private_case":
            doc["visibility"] = "private"
        counts[result["input_class"]] += 1
        if not args.dry_run:
            case_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
    print("counts:", dict(sorted(counts.items())))
    if unresolved:
        print("unresolved:", ", ".join(unresolved[:20]))
    print("dry-run" if args.dry_run else "applied")
    return 0 if not unresolved else 1


if __name__ == "__main__":
    raise SystemExit(main())
