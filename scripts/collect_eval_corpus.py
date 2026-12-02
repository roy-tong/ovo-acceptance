#!/usr/bin/env python3
"""Collect the public evaluation corpora for the four OVO products.

The collector deliberately reuses Askovo's collection code:

* Hacker News through ``connectors/collect_hn.py`` (Algolia public API);
* GitHub through ``sure_engine._collect_github`` (official Search API);
* RSS through the product platform registry's supported feeds;
* vendor pricing pages through a read-only HTTP fetch.

It never logs in, never reads cookies, never touches a browser profile and
never writes to an external platform. Every output row carries its source URL,
collection time and query so a case input can be traced back to the snapshot.

Usage (from ``ovo-lab/``):

    python3 scripts/collect_eval_corpus.py --product askovo
    python3 scripts/collect_eval_corpus.py --product growovo
    python3 scripts/collect_eval_corpus.py --product folovo --with-rss
    python3 scripts/collect_eval_corpus.py --product verovo
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent
DATASETS = ROOT / "benchmarks" / "datasets"
TOPICS_PATH = DATASETS / "topics.json"
ASKOVO_SCRIPTS = FAMILY / "Askovo" / "skills" / "askovo" / "scripts"
CONNECTORS = ASKOVO_SCRIPTS / "connectors"
USER_AGENT = "ovo-eval-dataset/1.0 (public-source collection; contact roy-tong)"
AUTHOR_SALT = "ovo-eval-public-corpus-2026-12"
COLLECTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")

sys.path.insert(0, str(CONNECTORS))
sys.path.insert(0, str(ASKOVO_SCRIPTS))

try:
    from connectors import collect_hn  # type: ignore
    import common as connector_common  # type: ignore
except Exception as exc:  # pragma: no cover - explicit environment failure
    raise SystemExit("cannot import Askovo connectors from %s: %s" % (CONNECTORS, exc))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(payload: bytes) -> str:
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def strip_html(value: str) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: List[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip and data.strip():
            self.parts.append(data.strip())

    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def fetch(url: str, timeout: int = 30, retries: int = 2,
          redirects: int = 5) -> Dict[str, Any]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = response.read(8 * 1024 * 1024 + 1)
                if len(payload) > 8 * 1024 * 1024:
                    raise RuntimeError("response exceeds 8 MiB")
                return {
                    "status": getattr(response, "status", 200),
                    "url": response.geturl(),
                    "bytes": payload,
                    "content_type": response.headers.get("Content-Type", ""),
                }
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308) and redirects > 0:
                location = exc.headers.get("Location")
                if location:
                    return fetch(urllib.parse.urljoin(url, location), timeout,
                                 retries, redirects - 1)
            last = exc
            if attempt < retries:
                time.sleep(2.0 * (attempt + 1))
        except Exception as exc:  # noqa: BLE001 - collected as a recorded failure
            last = exc
            if attempt < retries:
                time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("fetch failed for %s: %s" % (url.split("?", 1)[0], last))


# ---------------------------------------------------------------------------
# Hacker News


def normalize_hn(record: Dict[str, Any], topic: Dict[str, Any], query: str,
                 kind: str = "comment") -> Dict[str, Any]:
    text = record.get("text") or ""
    return {
        "record_id": record["record_id"],
        "dataset_id": "hackernews",
        "source_platform": "hackernews",
        "source_type": kind,
        "source_url": record.get("source_url"),
        "source_tier": record.get("source_tier", "official_public_api"),
        "source_query": query,
        "topic_id": topic["topic_id"],
        "topic_label": topic["label"],
        "split": topic["split"],
        "capability": topic.get("capability"),
        "thread_id": (record.get("parent_id") or "").replace("hn_story:", "") or record.get("objectID"),
        "thread_title": record.get("thread_title") or "",
        "thread_url": record.get("thread_url") or "",
        "created_at": record.get("created_at") or "",
        "collected_at": COLLECTED_AT,
        "author_hash": record.get("author_hash"),
        "text": text,
        "text_excerpt": text[:400],
        "text_hash": record.get("text_hash") or sha256_text(text),
        "score": record.get("score"),
        "reply_count": record.get("reply_count"),
        "quality_score": record.get("quality_score"),
        "quality_flags": record.get("quality_flags") or [],
        "connector": "hackernews-algolia",
        "connector_revision": "1",
    }


def collect_hn_comments(topics: List[Dict[str, Any]], per_query: int,
                        after_utc: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for topic in topics:
        for query in topic.get("hn_queries") or []:
            print("  HN comments: %s :: %s" % (topic["topic_id"], query), flush=True)
            try:
                hits = collect_hn.collect(
                    {"queries": [query], "after_utc": after_utc},
                    per_query, 100, 0.35, 15, "eval-%s" % topic["topic_id"])
            except Exception as exc:  # noqa: BLE001
                print("    WARN %s" % exc, flush=True)
                continue
            for hit in hits:
                rows.append(normalize_hn(hit, topic, query, "comment"))
            print("    %d rows" % len(hits), flush=True)
    return rows


def collect_hn_stories(topics: List[Dict[str, Any]], per_query: int,
                       after_utc: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for topic in topics:
        for query in topic.get("hn_queries") or []:
            print("  HN stories: %s :: %s" % (topic["topic_id"], query), flush=True)
            url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({
                "query": query,
                "tags": "story",
                "hitsPerPage": min(50, per_query),
                "numericFilters": "created_at_i>=%d" % after_utc,
            })
            try:
                payload = connector_common.request_json(url, timeout=20, retries=2)
            except Exception as exc:  # noqa: BLE001
                print("    WARN %s" % exc, flush=True)
                continue
            for hit in payload.get("hits", [])[:per_query]:
                object_id = str(hit.get("objectID") or "")
                title = connector_common.clean_text(hit.get("title") or "")
                if not object_id or not title:
                    continue
                text = connector_common.clean_text(
                    hit.get("story_text") or hit.get("url") or title)
                rows.append({
                    "record_id": "hn:%s" % object_id,
                    "dataset_id": "hackernews",
                    "source_platform": "hackernews",
                    "source_type": "story",
                    "source_url": "https://news.ycombinator.com/item?id=%s" % object_id,
                    "source_tier": "official_public_api",
                    "source_query": query,
                    "topic_id": topic["topic_id"],
                    "topic_label": topic["label"],
                    "split": topic["split"],
                    "capability": topic.get("capability"),
                    "thread_id": object_id,
                    "thread_title": title,
                    "thread_url": "https://news.ycombinator.com/item?id=%s" % object_id,
                    "story_url": hit.get("url") or "",
                    "created_at": hit.get("created_at") or "",
                    "collected_at": COLLECTED_AT,
                    "author_hash": connector_common.author_hash(hit.get("author")),
                    "text": text,
                    "text_excerpt": text[:400],
                    "text_hash": sha256_text(text),
                    "score": hit.get("points"),
                    "reply_count": hit.get("num_comments"),
                    "quality_score": None,
                    "quality_flags": [],
                    "connector": "hackernews-algolia",
                    "connector_revision": "1",
                })
            print("    %d rows" % len(payload.get("hits", [])[:per_query]), flush=True)
    return rows


# ---------------------------------------------------------------------------
# GitHub


def github_collect(query: str, limit: int, kind: str) -> List[Dict[str, Any]]:
    import sure_engine  # type: ignore

    for attempt in range(3):
        try:
            return sure_engine._collect_github(query, limit, kind)
        except RuntimeError as exc:
            if "rate limit" not in str(exc).lower() or attempt >= 2:
                raise
            print("    GitHub rate limit, waiting 70s", flush=True)
            time.sleep(70)
    return []


def normalize_github(item: Dict[str, Any], topic: Dict[str, Any], query: str) -> Dict[str, Any]:
    author = item.get("author") or ""
    author_hash = ("sha256:" + hashlib.sha256(
        ("%s:%s" % (AUTHOR_SALT, author.lower())).encode("utf-8")).hexdigest()[:24]) if author else None
    context = item.get("context") or ""
    repo = context.rsplit("/", 1)[-1] if context else ""
    text = item.get("text") or item.get("title") or ""
    return {
        "record_id": item["id"],
        "dataset_id": "github",
        "source_platform": "github",
        "source_type": "issue",
        "source_url": item.get("url"),
        "source_tier": "official_public_api",
        "source_query": query,
        "topic_id": topic["topic_id"],
        "topic_label": topic["label"],
        "split": topic["split"],
        "capability": topic.get("capability"),
        "thread_id": item["id"],
        "thread_title": item.get("title") or "",
        "thread_url": item.get("url"),
        "repository": repo,
        "created_at": item.get("created_at") or "",
        "collected_at": COLLECTED_AT,
        "author_hash": author_hash,
        "text": text,
        "text_excerpt": text[:400],
        "text_hash": sha256_text(text),
        "score": None,
        "reply_count": None,
        "quality_score": None,
        "quality_flags": [],
        "connector": "github-search-api",
        "connector_revision": "1",
    }


def collect_github(topics: List[Dict[str, Any]], per_query: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for topic in topics:
        for query in topic.get("github_queries") or []:
            print("  GitHub: %s :: %s" % (topic["topic_id"], query), flush=True)
            kind = "repositories" if "stars:" in query or "topic:" in query else "issues"
            try:
                items = github_collect(query, per_query, kind)
            except Exception as exc:  # noqa: BLE001
                print("    WARN %s" % exc, flush=True)
                items = []
            for item in items:
                row = normalize_github(item, topic, query)
                row["source_type"] = "repository" if kind == "repositories" else "issue"
                rows.append(row)
            print("    %d rows" % len(items), flush=True)
            time.sleep(6.5)
    return rows


# ---------------------------------------------------------------------------
# RSS


def parse_feed(payload: bytes) -> List[Dict[str, Any]]:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    items: List[Dict[str, Any]] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for node in root.findall(".//item") + root.findall(".//atom:entry", ns):
        def text(tag: str) -> str:
            found = node.find(tag)
            if found is None:
                found = node.find("atom:" + tag, ns)
            return "".join(found.itertext()).strip() if found is not None else ""
        link = text("link")
        if not link:
            found = node.find("atom:link", ns)
            link = found.get("href", "") if found is not None else ""
        items.append({
            "title": strip_html(text("title")),
            "link": link,
            "published": text("pubDate") or text("published") or text("updated"),
            "summary": strip_html(text("description") or text("summary") or text("content")),
        })
    return items


def topic_for_text(text: str, topics: List[Dict[str, Any]]) -> Dict[str, Any]:
    lowered = text.lower()
    best = None
    best_hits = 0
    for topic in topics:
        hits = sum(1 for keyword in topic.get("rss_keywords") or []
                   if keyword.lower() in lowered)
        if hits > best_hits:
            best, best_hits = topic, hits
    return best or topics[0]


def collect_rss(topics: List[Dict[str, Any]], feeds: List[Dict[str, Any]],
                per_feed: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for feed in feeds:
        print("  RSS: %s" % feed["feed_id"], flush=True)
        try:
            response = fetch(feed["url"], timeout=25, retries=1)
        except Exception as exc:  # noqa: BLE001
            print("    WARN %s" % exc, flush=True)
            continue
        items = parse_feed(response["bytes"])[:per_feed]
        for item in items:
            if not item["title"] or not item["link"]:
                continue
            topic = topic_for_text(item["title"] + " " + item["summary"], topics)
            text = item["summary"] or item["title"]
            rows.append({
                "record_id": "rss:" + hashlib.sha256(item["link"].encode()).hexdigest()[:16],
                "dataset_id": "rss",
                "source_platform": "rss",
                "source_type": "article",
                "source_url": item["link"],
                "source_tier": "publisher_rss",
                "source_query": feed["feed_id"],
                "publisher": feed["source"],
                "topic_id": topic["topic_id"],
                "topic_label": topic["label"],
                "split": topic["split"],
                "capability": topic.get("capability"),
                "thread_id": None,
                "thread_title": item["title"],
                "thread_url": item["link"],
                "created_at": item["published"],
                "collected_at": COLLECTED_AT,
                "author_hash": None,
                "text": text,
                "text_excerpt": text[:400],
                "text_hash": sha256_text(text),
                "score": None,
                "reply_count": None,
                "quality_score": None,
                "quality_flags": [],
                "connector": "rss",
                "connector_revision": "1",
            })
        print("    %d rows" % len(items), flush=True)
    return rows


# ---------------------------------------------------------------------------
# Pricing pages


def collect_pricing(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for source in sources:
        print("  pricing: %s" % source["source_id"], flush=True)
        row = {
            "source_id": source["source_id"],
            "vendor": source["vendor"],
            "url": source["url"],
            "fetched_at": now(),
            "status": None,
            "bytes": 0,
            "sha256": None,
            "content_type": "",
            "title": "",
            "text": "",
            "error": None,
        }
        try:
            response = fetch(source["url"], timeout=30, retries=1)
            parser = TextExtractor()
            parser.feed(response["bytes"].decode("utf-8", errors="replace"))
            text = parser.text()
            row.update({
                "status": response["status"],
                "bytes": len(response["bytes"]),
                "sha256": sha256_bytes(response["bytes"]),
                "content_type": response["content_type"],
                "title": text[:160],
                "text": text[:30000],
            })
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
        rows.append(row)
        print("    %s" % (row["status"] or row["error"]), flush=True)
    return rows


# ---------------------------------------------------------------------------
# Driver


def dataset_dir(product: str) -> Path:
    return DATASETS / product


def merge_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = {}
    for row in rows:
        seen[row["record_id"]] = row
    return sorted(seen.values(), key=lambda item: (item.get("topic_id", ""),
                                                   item.get("created_at") or "",
                                                   item.get("record_id")))


def manifest(product: str, rows: List[Dict[str, Any]], extra: Dict[str, Any]) -> None:
    path = dataset_dir(product) / "corpus.jsonl"
    counts: Dict[str, int] = {}
    platforms: Dict[str, int] = {}
    splits: Dict[str, int] = {}
    for row in rows:
        counts[row["topic_id"]] = counts.get(row["topic_id"], 0) + 1
        platforms[row["source_platform"]] = platforms.get(row["source_platform"], 0) + 1
        splits[row.get("split") or "unknown"] = splits.get(row.get("split") or "unknown", 0) + 1
    payload = {
        "schema": "ovo.eval-dataset/1",
        "dataset_id": "%s-public-corpus" % product,
        "product": product,
        "collected_at": COLLECTED_AT,
        "corpus_ref": "benchmarks/datasets/%s/corpus.jsonl" % product,
        "record_count": len(rows),
        "by_platform": platforms,
        "by_split": splits,
        "by_topic": counts,
        "sha256": sha256_bytes(path.read_bytes()) if path.exists() else None,
        "source_policy": {
            "access": "official public APIs and publisher RSS; no login, cookie or browser profile",
            "author_identity": "HN and GitHub author identifiers are salted hashes",
            "terms": "source registry marks Reddit supported only through an approved Data API app; X limited; blocked sources stay blocked",
        },
        "coverage_gaps": extra.pop("coverage_gaps", []),
        "notes": "Public snapshot for evaluation inputs. It is not a representative market sample.",
    }
    payload.update(extra)
    write_json(dataset_dir(product) / "manifest.json", payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product", required=True,
                        choices=["askovo", "growovo", "folovo", "verovo", "all"])
    parser.add_argument("--hn-per-query", type=int, default=120)
    parser.add_argument("--github-per-query", type=int, default=30)
    parser.add_argument("--rss-per-feed", type=int, default=40)
    parser.add_argument("--with-rss", action="store_true",
                        help="also collect RSS articles into the Folovo corpus")
    parser.add_argument("--skip-hn", action="store_true")
    parser.add_argument("--skip-github", action="store_true")
    parser.add_argument("--skip-pricing", action="store_true")
    args = parser.parse_args()

    connector_common.configure(
        user_agent=USER_AGENT,
        author_salt=AUTHOR_SALT,
        primary_after_utc=1704067200,
    )
    topics_doc = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    products = list(topics_doc["products"]) if args.product == "all" else [args.product]
    if args.product == "verovo":
        products = ["verovo"]

    for product in products:
        print("== %s ==" % product, flush=True)
        out = dataset_dir(product)
        if product == "verovo":
            rows = []
            if not args.skip_pricing:
                rows = collect_pricing(topics_doc["pricing_sources"])
                write_jsonl(out / "pricing-sources.jsonl", rows)
            manifest(product, read_jsonl(out / "corpus.jsonl"), {
                "pricing_sources": len(rows),
                "coverage_gaps": ["Azure/Vertex pages may be JS-rendered; failures are recorded with status/error."],
            })
            continue

        topic_rows = topics_doc["products"][product]["topics"]
        rows: List[Dict[str, Any]] = []
        if not args.skip_hn:
            rows.extend(collect_hn_comments(topic_rows, args.hn_per_query, 1704067200))
            rows.extend(collect_hn_stories(topic_rows, 40, 1704067200))
        if not args.skip_github:
            rows.extend(collect_github(topic_rows, args.github_per_query))
        if args.with_rss and product == "folovo":
            rows.extend(collect_rss(topic_rows, topics_doc["rss_feeds"], args.rss_per_feed))
        rows = merge_rows(rows)
        path = out / "corpus.jsonl"
        write_jsonl(path, rows)
        print("wrote %d records to %s" % (len(rows), path), flush=True)
        manifest(product, rows, {
            "coverage_gaps": [
                "Reddit was not collected: the public endpoint refused this network and no approved Data API app is configured.",
                "X was not collected: it requires an authorized session and is limited in the source registry.",
                "arXiv was not collected: the export endpoint timed out during collection.",
            ],
        })


if __name__ == "__main__":
    main()
