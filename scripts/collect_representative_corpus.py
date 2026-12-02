#!/usr/bin/env python3
"""Collect a small representativeness corpus for industry/language diversity.

Sources: Chinese tech RSS, healthcare/finance/B2B/consumer RSS, Hacker News
queries for non-developer industries, and GitHub topic repositories. It does
not replace the product corpora; it is a diagnostic slice for asking whether
the eval set only works on English developer/startup content.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks" / "datasets" / "industry"
UA = "ovo-eval-representativeness/1.0"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CJK = re.compile(r"[\u4e00-\u9fff]")

FEEDS = [
    ("chinese_tech", "qbitai", "https://www.qbitai.com/feed"),
    ("chinese_tech", "sspai", "https://sspai.com/feed"),
    ("chinese_tech", "ifanr", "https://www.ifanr.com/feed"),
    ("chinese_tech", "leiphone", "https://www.leiphone.com/feed"),
    ("chinese_tech", "geekpark", "https://www.geekpark.net/rss"),
    ("chinese_tmtpost", "tmtpost", "https://www.tmtpost.com/rss.xml"),
    ("healthcare", "healthcareitnews", "https://www.healthcareitnews.com/rss.xml"),
    ("finance", "finextra", "https://www.finextra.com/rss/headlines.aspx"),
    ("b2b_saas", "saastr", "https://www.saastr.com/feed/"),
    ("consumer_electronics", "theverge", "https://www.theverge.com/rss/index.xml"),
]

HN_QUERIES = [
    ("healthcare", "healthcare AI"),
    ("finance", "fintech startup"),
    ("consumer_electronics", "consumer hardware"),
    ("b2b_saas", "B2B SaaS"),
    ("local_services", "local services software"),
]

GITHUB_QUERIES = [
    ("healthcare", "topic:healthcare stars:>50"),
    ("finance", "topic:fintech stars:>50"),
    ("consumer_electronics", "topic:consumer-electronics stars:>30"),
    ("b2b_saas", "topic:b2b stars:>50"),
    ("local_services", "topic:ecommerce stars:>50"),
    ("chinese_tech", '"人工智能" in:readme stars:>50'),
]


def get(url: str, timeout: int = 25, retries: int = 2) -> bytes:
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read(4 * 1024 * 1024)
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries:
                time.sleep(2 + attempt * 2)
    raise RuntimeError("GET failed %s: %s" % (url, last))


def get_json(url: str) -> Dict[str, Any]:
    return json.loads(get(url).decode("utf-8"))


def strip_html(value: str) -> str:
    value = unescape(value or "")
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return WS_RE.sub(" ", value).strip()


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: List[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in ("script", "style", "noscript"):
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip and data.strip():
            self.parts.append(data.strip())

    def text(self) -> str:
        return WS_RE.sub(" ", " ".join(self.parts)).strip()


def rss_rows(industry: str, source: str, url: str) -> List[Dict[str, Any]]:
    payload = get(url)
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    rows = []
    for node in root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry"):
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
        text_body = body or title
        rows.append({
            "record_id": "industry:%s" % hashlib.sha256(link.encode()).hexdigest()[:16],
            "industry": industry,
            "source_platform": "rss",
            "source_type": "article",
            "source_url": link,
            "publisher": source,
            "thread_title": title,
            "text": text_body,
            "created_at": text("pubDate") or text("published") or text("updated"),
            "collected_at": NOW,
            "text_hash": "sha256:" + hashlib.sha256(text_body.encode()).hexdigest(),
        })
    return rows


def hn_rows(industry: str, query: str, limit: int = 30) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode({"query": query, "tags": "comment",
                                     "hitsPerPage": 50})
    payload = get_json("https://hn.algolia.com/api/v1/search?" + params)
    rows = []
    for hit in payload.get("hits", [])[:limit]:
        text = strip_html(hit.get("comment_text") or hit.get("story_text") or hit.get("title") or "")
        if len(text) < 80:
            continue
        rows.append({
            "record_id": "industry:hn:%s" % hit.get("objectID"),
            "industry": industry,
            "source_platform": "hackernews",
            "source_type": "comment",
            "source_url": "https://news.ycombinator.com/item?id=%s" % hit.get("objectID"),
            "publisher": "Hacker News",
            "thread_title": strip_html(hit.get("story_title") or hit.get("title") or ""),
            "text": text,
            "created_at": hit.get("created_at"),
            "collected_at": NOW,
            "text_hash": "sha256:" + hashlib.sha256(text.encode()).hexdigest(),
        })
    return rows


def github_rows(industry: str, query: str, limit: int = 20) -> List[Dict[str, Any]]:
    import sys
    sys.path.insert(0, str(ROOT.parent / "Askovo" / "skills" / "askovo" / "scripts"))
    import sure_engine  # type: ignore

    items = sure_engine._collect_github(query, limit, "repositories")
    rows = []
    for item in items:
        text = item.get("text") or item.get("title") or ""
        rows.append({
            "record_id": "industry:github:%s" % item["id"].split(":")[-1],
            "industry": industry,
            "source_platform": "github",
            "source_type": "repository",
            "source_url": item.get("url"),
            "publisher": "GitHub",
            "thread_title": item.get("title") or "",
            "text": text,
            "created_at": item.get("created_at"),
            "collected_at": NOW,
            "text_hash": "sha256:" + hashlib.sha256(text.encode()).hexdigest(),
        })
    return rows


def main() -> None:
    rows: List[Dict[str, Any]] = []
    for industry, source, url in FEEDS:
        print("RSS", industry, source, flush=True)
        try:
            rows.extend(rss_rows(industry, source, url))
        except Exception as exc:  # noqa: BLE001
            print("  WARN", exc, flush=True)
    for industry, query in HN_QUERIES:
        print("HN", industry, query, flush=True)
        try:
            rows.extend(hn_rows(industry, query))
        except Exception as exc:  # noqa: BLE001
            print("  WARN", exc, flush=True)
    for industry, query in GITHUB_QUERIES:
        print("GH", industry, query, flush=True)
        try:
            rows.extend(github_rows(industry, query))
        except Exception as exc:  # noqa: BLE001
            print("  WARN", exc, flush=True)
        time.sleep(6.5)
    seen = {row["record_id"]: row for row in rows}
    rows = sorted(seen.values(), key=lambda row: (row["industry"],
                                                  row["source_type"],
                                                  row["record_id"]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "corpus.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    by_industry: Dict[str, int] = {}
    by_source: Dict[str, int] = {}
    cjk = 0
    for row in rows:
        by_industry[row["industry"]] = by_industry.get(row["industry"], 0) + 1
        by_source[row["source_platform"]] = by_source.get(row["source_platform"], 0) + 1
        if CJK.search(row.get("text") or ""):
            cjk += 1
    manifest = {
        "schema": "ovo.eval-dataset/1",
        "dataset_id": "industry-representativeness",
        "product": "family",
        "collected_at": NOW,
        "record_count": len(rows),
        "corpus_ref": "benchmarks/datasets/industry/corpus.jsonl",
        "by_platform": by_source,
        "by_topic": by_industry,
        "by_split": {"representativeness": len(rows)},
        "sha256": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_policy": {
            "access": "publisher RSS and public APIs",
            "terms": "publisher feeds and public platform APIs; no login",
        },
        "coverage_gaps": [
            "This is a diagnostic slice, not a representative market sample.",
            "Chinese feeds that returned HTML instead of RSS were skipped.",
        ],
        "notes": "%d rows (%d with CJK text) across healthcare, finance, consumer electronics, B2B SaaS, local services and Chinese tech." % (len(rows), cjk),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote %d rows; CJK %d" % (len(rows), cjk))


if __name__ == "__main__":
    main()
