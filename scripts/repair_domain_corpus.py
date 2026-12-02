#!/usr/bin/env python3
"""Canonicalize domain-corpus hashes/dates and refresh the manifest.

The domain corpus originally kept upstream truncated hashes for some HN rows and
left arXiv ``created_at`` empty. This script recomputes ``sha256(text)`` for
every row and fills arXiv month precision from the arXiv id. Run with
``--dry-run`` first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "benchmarks" / "datasets" / "domains"
CORPUS = DATASET / "corpus.jsonl"
MANIFEST = DATASET / "manifest.json"
CATALOG = ROOT / "benchmarks" / "datasets" / "catalog.json"


def _text_hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _arxiv_month(url: str) -> str:
    match = re.search(r"arxiv\.org/abs/(\d{2})(\d{2})\.", url)
    if match:
        return "20%s-%s" % (match.group(1), match.group(2))
    match = re.search(r"arxiv\.org/abs/[a-z\-]+/(\d{2})(\d{2})", url)
    if match:
        return "20%s-%s" % (match.group(1), match.group(2))
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    rows = [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    changed_hash = 0
    filled_dates = 0
    unknown_dates = 0
    for row in rows:
        text = str(row.get("text") or "")
        canonical = _text_hash(text)
        if row.get("text_hash") != canonical:
            changed_hash += 1
        row["text_hash"] = canonical
        row["text_hash_algorithm"] = "sha256(text)"
        if not str(row.get("created_at") or "").strip():
            if row.get("source_platform") == "arxiv":
                month = _arxiv_month(str(row.get("source_url") or ""))
                if month:
                    row["created_at"] = month
                    row["created_at_precision"] = "month"
                    filled_dates += 1
                else:
                    row["created_at_precision"] = "unknown"
                    unknown_dates += 1
            else:
                row["created_at_precision"] = "unknown"
                unknown_dates += 1
    seen = set()
    deduped = []
    for row in rows:
        key = (row["text_hash"], row.get("domain"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    duplicates_removed = len(rows) - len(deduped)
    rows = deduped
    hashes = Counter(row["text_hash"] for row in rows)
    by_hash = {}
    for row in rows:
        by_hash.setdefault(row["text_hash"], set()).add(row.get("domain"))
    duplicate_hashes = sum(1 for count in hashes.values() if count > 1)
    cross_domain = sum(1 for domains in by_hash.values() if len(domains) > 1)
    summary = {
        "rows": len(rows),
        "hash_changed": changed_hash,
        "dates_filled": filled_dates,
        "unknown_dates": unknown_dates,
        "duplicate_text_hashes": duplicate_hashes,
        "cross_domain_duplicates": cross_domain,
        "cjk": sum(1 for row in rows if row.get("cjk")),
        "duplicates_removed": duplicates_removed,
    }
    if args.dry_run:
        print(summary)
        return 0
    CORPUS.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                      encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["record_count"] = len(rows)
    manifest["sha256"] = "sha256:" + hashlib.sha256(CORPUS.read_bytes()).hexdigest()
    manifest["by_platform"] = dict(sorted(Counter(
        row.get("source_platform") for row in rows).items()))
    manifest["by_topic"] = dict(sorted(Counter(row.get("domain") for row in rows).items()))
    manifest["by_split"] = {"domain": len(rows)}
    manifest["cjk_count"] = summary["cjk"]
    manifest["text_hash_algorithm"] = "sha256(text)"
    manifest["duplicate_text_hashes"] = duplicate_hashes
    manifest["cross_domain_duplicates"] = cross_domain
    manifest["empty_created_at"] = sum(
        1 for row in rows if not str(row.get("created_at") or "").strip())
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    if CATALOG.is_file():
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        for entry in catalog.get("datasets") or []:
            if entry.get("dataset_id") == manifest.get("dataset_id"):
                entry.update({
                    "record_count": manifest["record_count"],
                    "sha256": manifest["sha256"],
                    "by_platform": manifest["by_platform"],
                    "by_topic": manifest["by_topic"],
                    "by_split": manifest["by_split"],
                })
        CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
