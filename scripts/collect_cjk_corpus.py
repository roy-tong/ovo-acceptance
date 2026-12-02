#!/usr/bin/env python3
"""Collect a Chinese-language tech corpus from public RSS/Atom feeds and GitHub.

Sources: Chinese tech media RSS, IT之家, cnBeta, V2EX Atom feeds, and GitHub
repositories with Chinese README/description queries. Every row is checked for
CJK text; the manifest reports the CJK share explicitly.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks" / "datasets" / "cjk"
ASKOVO = ROOT.parent / "Askovo" / "skills" / "askovo" / "scripts"
sys.path.insert(0, str(ASKOVO))
UA = "ovo-eval-cjk-corpus/1.0"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CJK = re.compile(r"[\u4e00-\u9fff]")

FEEDS = [
    ("ai", "qbitai", "https://www.qbitai.com/feed"),
    ("ai", "leiphone", "https://www.leiphone.com/feed"),
    ("general_tech", "geekpark", "https://www.geekpark.net/rss"),
    ("general_tech", "tmtpost", "https://www.tmtpost.com/rss.xml"),
    ("consumer", "ifanr", "https://www.ifanr.com/feed"),
    ("consumer", "sspai", "https://sspai.com/feed"),
    ("general_tech", "ithome", "https://www.ithome.com/rss/"),
    ("general_tech", "cnbeta", "https://www.cnbeta.com.tw/backend.php"),
    ("internet", "v2ex", "https://www.v2ex.com/index.xml"),
    ("internet", "v2ex-tech", "https://www.v2ex.com/feed/tab/tech.xml"),
    ("internet", "v2ex-qna", "https://www.v2ex.com/feed/tab/qna.xml"),
    ("career", "v2ex-jobs", "https://www.v2ex.com/feed/tab/jobs.xml"),
]

GITHUB_QUERIES = [
    ("ai", '"人工智能" in:readme stars:>50'),
    ("embodied_ai", '"机器人" in:readme stars:>50'),
    ("smart_hardware", '"智能硬件" in:readme stars:>20'),
    ("finance", '"金融科技" in:readme stars:>20'),
    ("healthcare", '"医疗" in:readme stars:>20'),
    ("internet", '"本地生活" in:readme stars:>20'),
    ("consumer", '"消费电子" in:readme stars:>20'),
]


def get(url: str, timeout: int = 25, retries: int = 2) -> bytes:
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read(6 * 1024 * 1024)
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries:
                time.sleep(2 + attempt * 2)
    raise RuntimeError("GET failed %s: %s" % (url, last))


def strip_html(value: str) -> str:
    value = unescape(value or "")
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return WS_RE.sub(" ", value).strip()


def text_hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def feed_rows(topic: str, source: str, url: str) -> List[Dict[str, Any]]:
    payload = get(url)
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    nodes = root.findall(".//item") + root.findall(
        ".//{http://www.w3.org/2005/Atom}entry")
    rows = []
    for node in nodes:
        def text(tag: str) -> str:
            found = node.find(tag)
            if found is None:
                found = node.find("{http://www.w3.org/2005/Atom}" + tag)
            return "".join(found.itertext()).strip() if found is not None else ""
        title = strip_html(text("title"))
        link = text("link")
        if not link:
            found = node.find("{http://www.w3.org/2005/Atom}link")
            link = found.get("href", "") if found is not None else ""
        body = strip_html(text("description") or text("summary") or text("content"))
        if not title or not link:
            continue
        body = body or title
        if not CJK.search(title + body):
            continue
        rows.append({
            "record_id": "cjk:%s" % hashlib.sha256(link.encode()).hexdigest()[:16],
            "topic": topic,
            "source_platform": "rss",
            "source_type": "article",
            "source_url": link,
            "publisher": source,
            "title": title,
            "text": body,
            "created_at": text("pubDate") or text("published") or text("updated"),
            "collected_at": NOW,
            "text_hash": text_hash(body),
            "cjk": True,
        })
    return rows


def github_rows(topic: str, query: str, limit: int = 30) -> List[Dict[str, Any]]:
    import sure_engine  # type: ignore

    items = sure_engine._collect_github(query, limit, "repositories")
    rows = []
    for item in items:
        text = item.get("text") or item.get("title") or ""
        if not CJK.search(text + (item.get("title") or "")):
            continue
        rows.append({
            "record_id": "cjk:github:%s" % item["id"].split(":")[-1],
            "topic": topic,
            "source_platform": "github",
            "source_type": "repository",
            "source_url": item.get("url"),
            "publisher": "GitHub",
            "title": item.get("title") or "",
            "text": text,
            "created_at": item.get("created_at") or "",
            "collected_at": NOW,
            "text_hash": text_hash(text),
            "cjk": True,
        })
    return rows


def main() -> None:
    rows: List[Dict[str, Any]] = []
    for topic, source, url in FEEDS:
        print("RSS %s %s" % (topic, source), flush=True)
        try:
            rows.extend(feed_rows(topic, source, url))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    for topic, query in GITHUB_QUERIES:
        print("GH %s %s" % (topic, query), flush=True)
        try:
            rows.extend(github_rows(topic, query))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
        time.sleep(6.5)
    seen = {row["record_id"]: row for row in rows}
    rows = sorted(seen.values(), key=lambda row: (row["topic"], row["source_platform"],
                                                  row["record_id"]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "corpus.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    by_topic: Dict[str, int] = {}
    by_source: Dict[str, int] = {}
    for row in rows:
        by_topic[row["topic"]] = by_topic.get(row["topic"], 0) + 1
        by_source[row["source_platform"]] = by_source.get(row["source_platform"], 0) + 1
    manifest = {
        "schema": "ovo.eval-dataset/1",
        "dataset_id": "cjk-tech-corpus",
        "product": "family",
        "collected_at": NOW,
        "record_count": len(rows),
        "corpus_ref": "benchmarks/datasets/cjk/corpus.jsonl",
        "by_platform": by_source,
        "by_topic": by_topic,
        "by_split": {"cjk": len(rows)},
        "sha256": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_policy": {
            "access": "publisher RSS/Atom and public GitHub API",
            "terms": "public feeds and public repositories; no login",
        },
        "coverage_gaps": [
            "Chinese feeds that returned HTML instead of RSS were skipped.",
            "This is a convenience sample of Chinese tech media and communities.",
        ],
        "notes": "%d CJK rows across Chinese tech media, IT之家, cnBeta, V2EX and GitHub." % len(rows),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote %d rows; topics %s" % (len(rows), by_topic))


if __name__ == "__main__":
    main()
