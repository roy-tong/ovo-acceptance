#!/usr/bin/env python3
"""Collect a domain-focused corpus: internet, data, AI, smart hardware,
embodied AI and general technology.

Sources: Hacker News (Algolia), GitHub search, Chinese/English tech RSS and
arXiv RSS. Every row carries a domain label, source, URL, collection time and
text hash. This is a diagnostic corpus, not a representative market sample.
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
OUT = ROOT / "benchmarks" / "datasets" / "domains"
ASKOVO = ROOT.parent / "Askovo" / "skills" / "askovo" / "scripts"
sys.path.insert(0, str(ASKOVO / "connectors"))
sys.path.insert(0, str(ASKOVO))
from connectors import collect_hn  # type: ignore  # noqa: E402
import common as connector_common  # type: ignore  # noqa: E402

UA = "ovo-eval-domain-corpus/1.0"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CJK = re.compile(r"[\u4e00-\u9fff]")

DOMAINS = {
    "internet": {
        "label": "互联网",
        "hn": ["social network", "marketplace", "creator economy", "consumer internet"],
        "github": ["topic:social-network stars:>100", "topic:ecommerce stars:>100"],
        "keywords": ["social", "marketplace", "creator", "consumer", "platform",
                     "network", "ecommerce", "community", "subscription"],
    },
    "data": {
        "label": "数据",
        "hn": ["data engineering", "database", "analytics", "data pipeline"],
        "github": ["topic:data-engineering stars:>100", "topic:database stars:>100"],
        "keywords": ["data", "database", "analytics", "pipeline", "warehouse",
                     "etl", "sql", "streaming", "observability"],
    },
    "ai": {
        "label": "AI",
        "hn": ["LLM", "AI agents", "model evaluation", "RAG"],
        "github": ["topic:llm stars:>100", "topic:ai-agents stars:>100"],
        "keywords": ["llm", "ai", "agent", "model", "inference", "rag", "prompt",
                     "fine-tuning", "evaluation", "transformer"],
    },
    "smart_hardware": {
        "label": "智能硬件",
        "hn": ["smart home", "wearable", "consumer hardware", "IoT"],
        "github": ["topic:iot stars:>100", "topic:smart-home stars:>50"],
        "keywords": ["hardware", "device", "wearable", "iot", "smart home",
                     "sensor", "firmware", "consumer electronics", "gadget"],
    },
    "embodied_ai": {
        "label": "具身智能",
        "hn": ["embodied AI", "robotics", "humanoid robot", "autonomous driving"],
        "github": ["topic:robotics stars:>100", "topic:embodied-ai stars:>30"],
        "keywords": ["robot", "robotics", "embodied", "manipulation", "humanoid",
                     "autonomous", "drone", "slam", "locomotion", "actuator"],
    },
    "general_tech": {
        "label": "泛科技",
        "hn": ["semiconductor", "climate tech", "biotech", "quantum computing"],
        "github": ["topic:semiconductor stars:>50", "topic:climate-tech stars:>30"],
        "keywords": ["semiconductor", "chip", "climate", "energy", "biotech",
                     "space", "quantum", "materials", "battery", "manufacturing"],
    },
}

FEEDS = [
    ("chinese_tech", "qbitai", "https://www.qbitai.com/feed"),
    ("chinese_tech", "leiphone", "https://www.leiphone.com/feed"),
    ("chinese_tech", "geekpark", "https://www.geekpark.net/rss"),
    ("chinese_tech", "tmtpost", "https://www.tmtpost.com/rss.xml"),
    ("chinese_tech", "ifanr", "https://www.ifanr.com/feed"),
    ("chinese_tech", "sspai", "https://sspai.com/feed"),
    ("english_tech", "arstechnica", "https://arstechnica.com/feed/"),
    ("english_tech", "ieee-spectrum", "https://spectrum.ieee.org/feeds/feed.rss"),
    ("english_tech", "mit-tech-review", "https://www.technologyreview.com/feed/"),
]

ARXIV_FEEDS = [
    ("ai", "cs.AI", "https://rss.arxiv.org/rss/cs.AI"),
    ("ai", "cs.LG", "https://rss.arxiv.org/rss/cs.LG"),
    ("ai", "cs.CL", "https://rss.arxiv.org/rss/cs.CL"),
    ("ai", "cs.CV", "https://rss.arxiv.org/rss/cs.CV"),
    ("embodied_ai", "cs.RO", "https://rss.arxiv.org/rss/cs.RO"),
    ("data", "cs.DB", "https://rss.arxiv.org/rss/cs.DB"),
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


def get_json(url: str) -> Dict[str, Any]:
    return json.loads(get(url).decode("utf-8"))


def strip_html(value: str) -> str:
    value = unescape(value or "")
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return WS_RE.sub(" ", value).strip()


def text_hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def has_cjk(text: str) -> bool:
    return CJK.search(text) is not None


def classify(text: str, default: str = "general_tech") -> str:
    lowered = text.lower()
    best = default
    best_score = 0
    for domain, config in DOMAINS.items():
        score = sum(1 for keyword in config["keywords"] if keyword in lowered)
        if score > best_score:
            best, best_score = domain, score
    return best


# ---------------------------------------------------------------------------
# Hacker News


def hn_rows(domain: str, query: str, comments: int = 100,
            stories: int = 30) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        hits = collect_hn.collect({"queries": [query]}, comments, 100, 0.35, 15,
                                  "domain-%s" % domain)
    except Exception as exc:  # noqa: BLE001
        print("  WARN hn comments %s" % exc, flush=True)
        hits = []
    for hit in hits:
        text = hit.get("text") or ""
        if not text:
            continue
        rows.append({
            "record_id": hit["record_id"],
            "domain": domain,
            "subdomain": query,
            "source_platform": "hackernews",
            "source_type": "comment",
            "source_url": hit.get("source_url"),
            "title": hit.get("thread_title") or "",
            "text": text,
            "created_at": hit.get("created_at") or "",
            "collected_at": NOW,
            "author_hash": hit.get("author_hash"),
            "text_hash": hit.get("text_hash") or text_hash(text),
            "cjk": has_cjk(text),
        })
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({
        "query": query, "tags": "story", "hitsPerPage": stories,
    })
    try:
        payload = get_json(url)
    except Exception as exc:  # noqa: BLE001
        print("  WARN hn stories %s" % exc, flush=True)
        payload = {}
    for hit in payload.get("hits", [])[:stories]:
        object_id = str(hit.get("objectID") or "")
        title = strip_html(hit.get("title") or "")
        if not object_id or not title:
            continue
        text = strip_html(hit.get("story_text") or hit.get("url") or title)
        rows.append({
            "record_id": "hn:%s" % object_id,
            "domain": domain,
            "subdomain": query,
            "source_platform": "hackernews",
            "source_type": "story",
            "source_url": "https://news.ycombinator.com/item?id=%s" % object_id,
            "title": title,
            "text": text,
            "created_at": hit.get("created_at") or "",
            "collected_at": NOW,
            "author_hash": connector_common.author_hash(hit.get("author")),
            "text_hash": text_hash(text),
            "cjk": has_cjk(text),
        })
    return rows


# ---------------------------------------------------------------------------
# GitHub


def github_rows(domain: str, query: str, limit: int = 30) -> List[Dict[str, Any]]:
    import sure_engine  # type: ignore

    kind = "repositories" if "topic:" in query or "stars:" in query else "issues"
    items = sure_engine._collect_github(query, limit, kind)
    rows = []
    for item in items:
        text = item.get("text") or item.get("title") or ""
        rows.append({
            "record_id": "github:%s" % item["id"].split(":")[-1],
            "domain": domain,
            "subdomain": query,
            "source_platform": "github",
            "source_type": "repository" if kind == "repositories" else "issue",
            "source_url": item.get("url"),
            "title": item.get("title") or "",
            "text": text,
            "created_at": item.get("created_at") or "",
            "collected_at": NOW,
            "author_hash": ("sha256:" + hashlib.sha256(
                ("domain-corpus:%s" % (item.get("author") or "").lower()).encode()).hexdigest()[:24]
                if item.get("author") else None),
            "text_hash": text_hash(text),
            "cjk": has_cjk(text),
        })
    return rows


# ---------------------------------------------------------------------------
# RSS


def rss_rows(domain: str, source: str, url: str) -> List[Dict[str, Any]]:
    payload = get(url)
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    rows = []
    nodes = root.findall(".//item") + root.findall(
        ".//{http://www.w3.org/2005/Atom}entry")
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
        rows.append({
            "record_id": "domain:rss:%s" % hashlib.sha256(link.encode()).hexdigest()[:16],
            "domain": domain if domain else classify(title + " " + body),
            "subdomain": source,
            "source_platform": "rss",
            "source_type": "article",
            "source_url": link,
            "title": title,
            "text": body,
            "created_at": text("pubDate") or text("published") or text("updated"),
            "collected_at": NOW,
            "author_hash": None,
            "text_hash": text_hash(body),
            "cjk": has_cjk(body),
        })
    return rows


def arxiv_rows(domain: str, category: str, url: str) -> List[Dict[str, Any]]:
    payload = get(url)
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return []
    rows = []
    for node in root.findall(".//item"):
        title = strip_html("".join(node.find("title").itertext())
                           if node.find("title") is not None else "")
        link = "".join(node.find("link").itertext()) if node.find("link") is not None else ""
        description = strip_html("".join(node.find("description").itertext())
                                 if node.find("description") is not None else "")
        if not title or not link:
            continue
        text = description or title
        rows.append({
            "record_id": "domain:arxiv:%s" % hashlib.sha256(link.encode()).hexdigest()[:16],
            "domain": domain,
            "subdomain": category,
            "source_platform": "arxiv",
            "source_type": "paper",
            "source_url": link,
            "title": title,
            "text": text,
            "created_at": "",
            "collected_at": NOW,
            "author_hash": None,
            "text_hash": text_hash(text),
            "cjk": has_cjk(text),
        })
    return rows


def main() -> None:
    connector_common.configure(
        user_agent=UA,
        author_salt="ovo-domain-corpus-2026-12",
        primary_after_utc=1704067200,
    )
    rows: List[Dict[str, Any]] = []
    for domain, config in DOMAINS.items():
        for query in config["hn"]:
            print("HN %s :: %s" % (domain, query), flush=True)
            rows.extend(hn_rows(domain, query))
        for query in config["github"]:
            print("GH %s :: %s" % (domain, query), flush=True)
            try:
                rows.extend(github_rows(domain, query))
            except Exception as exc:  # noqa: BLE001
                print("  WARN %s" % exc, flush=True)
            time.sleep(6.5)
    for source_type, source, url in FEEDS:
        print("RSS %s :: %s" % (source_type, source), flush=True)
        try:
            rows.extend(rss_rows("", source, url))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    for domain, category, url in ARXIV_FEEDS:
        print("ARXIV %s :: %s" % (domain, category), flush=True)
        try:
            rows.extend(arxiv_rows(domain, category, url))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    seen = {row["record_id"]: row for row in rows}
    rows = sorted(seen.values(), key=lambda row: (row["domain"], row["source_platform"],
                                                  row["record_id"]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "corpus.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    by_domain: Dict[str, int] = {}
    by_source: Dict[str, int] = {}
    cjk = 0
    for row in rows:
        by_domain[row["domain"]] = by_domain.get(row["domain"], 0) + 1
        by_source[row["source_platform"]] = by_source.get(row["source_platform"], 0) + 1
        if row["cjk"]:
            cjk += 1
    manifest = {
        "schema": "ovo.eval-dataset/1",
        "dataset_id": "domain-corpus",
        "product": "family",
        "collected_at": NOW,
        "record_count": len(rows),
        "corpus_ref": "benchmarks/datasets/domains/corpus.jsonl",
        "by_platform": by_source,
        "by_topic": by_domain,
        "by_split": {"domain": len(rows)},
        "sha256": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_policy": {
            "access": "Hacker News Algolia, GitHub Search API, publisher RSS, arXiv RSS",
            "terms": "public APIs and publisher feeds; no login or browser profile",
        },
        "coverage_gaps": [
            "Domain tags are heuristic; a record can belong to more than one domain.",
            "arXiv RSS provides recent abstracts, not full papers.",
        ],
        "notes": "Domain corpus across internet, data, AI, smart hardware, embodied AI and general tech; %d CJK rows." % cjk,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote %d rows; CJK %d; domains %s" % (len(rows), cjk, by_domain))


if __name__ == "__main__":
    main()
