#!/usr/bin/env python3
"""Targeted Ask HN collection for thin capabilities.

Stack Exchange round 2 hit its daily quota. Hacker News has no equivalent
quota, so this collector fills the remaining thin capabilities with Ask HN
questions and their top-level comments.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks" / "datasets" / "real-requests" / "public-qa-hn.jsonl"
UA = "ovo-eval-request-collector/1.0"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

QUERIES = [
    ("askovo", "ASK-C07", "pricing"),
    ("askovo", "ASK-C07", "willingness to pay"),
    ("askovo", "ASK-C08", "MVP"),
    ("askovo", "ASK-C09", "churn"),
    ("askovo", "ASK-C05", "user needs"),
    ("askovo", "ASK-C10", "product discovery"),
    ("verovo", "VER-C01", "AI cost"),
    ("verovo", "VER-C02", "invoice"),
    ("verovo", "VER-C02", "billing"),
    ("verovo", "VER-C04", "model cost"),
    ("verovo", "VER-C07", "bill spike"),
    ("verovo", "VER-C08", "billing dispute"),
    ("verovo", "VER-C09", "vendor"),
    ("growovo", "GRO-C05", "SEO"),
    ("growovo", "GRO-C07", "conversion"),
    ("growovo", "GRO-C08", "onboarding"),
    ("folovo", "FOL-C05", "writing style"),
    ("folovo", "FOL-C06", "editing"),
    ("folovo", "FOL-C09", "report"),
    ("folovo", "FOL-C10", "content calendar"),
]


def get_json(url: str, timeout: int = 25, retries: int = 2) -> Dict[str, Any]:
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries:
                time.sleep(2 + attempt * 2)
    raise RuntimeError("GET failed %s: %s" % (url.split("?", 1)[0], last))


def clean_html(value: str) -> str:
    value = unescape(value or "")
    value = re.sub(r"<pre><code>(.*?)</code></pre>",
                   lambda m: "\n```\n" + m.group(1) + "\n```\n", value, flags=re.S)
    value = re.sub(r"<code>(.*?)</code>", lambda m: "`" + m.group(1) + "`",
                   value, flags=re.S)
    value = re.sub(r"<li>", "\n- ", value)
    value = re.sub(r"<br\s*/?>", "\n", value)
    value = re.sub(r"</p>", "\n\n", value)
    value = TAG_RE.sub("", value)
    return WS_RE.sub(" ", unescape(value)).strip()


def collect(product: str, capability: str, query: str,
            limit: int = 4) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode({
        "query": query, "tags": "story,ask_hn", "hitsPerPage": limit,
    })
    payload = get_json("https://hn.algolia.com/api/v1/search?" + params)
    rows = []
    for hit in payload.get("hits", []):
        story_id = hit.get("objectID")
        if not story_id:
            continue
        item = get_json("https://hacker-news.firebaseio.com/v0/item/%s.json" % story_id)
        if not item or not item.get("title"):
            continue
        comments = []
        for kid in (item.get("kids") or [])[:4]:
            comment = get_json("https://hacker-news.firebaseio.com/v0/item/%s.json" % kid)
            if comment and comment.get("text"):
                comments.append({"author": comment.get("by"),
                                 "text": clean_html(comment.get("text"))})
        rows.append({
            "record_id": "hn-ask:%s" % story_id,
            "product": product,
            "capability": capability,
            "source_type": "ask_hn",
            "site": "news.ycombinator.com",
            "source_url": "https://news.ycombinator.com/item?id=%s" % story_id,
            "title": item.get("title", ""),
            "question": clean_html(item.get("text") or item.get("title", "")),
            "answer": "\n\n".join(comment["text"] for comment in comments),
            "answer_author": ", ".join(comment["author"] or "" for comment in comments),
            "answer_score": None,
            "accepted": False,
            "question_score": item.get("score"),
            "answer_count": item.get("descendants"),
            "tags": ["ask_hn"],
            "created_at": datetime.fromtimestamp(item.get("time", 0),
                                                tz=timezone.utc).isoformat(),
            "collected_at": NOW,
            "license": "public HN content",
            "query": query,
            "user_role": "创业者/开发者",
        })
        time.sleep(0.25)
    return rows


def main() -> None:
    rows: List[Dict[str, Any]] = []
    for product, capability, query in QUERIES:
        print("HN %s %s :: %s" % (product, capability, query), flush=True)
        try:
            rows.extend(collect(product, capability, query))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    seen = {row["record_id"]: row for row in rows}
    rows = sorted(seen.values(), key=lambda row: (row["product"], row["capability"],
                                                  row["record_id"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print("wrote %d HN records to %s" % (len(rows), OUT), flush=True)


if __name__ == "__main__":
    main()
