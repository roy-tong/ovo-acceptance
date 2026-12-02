#!/usr/bin/env python3
"""Collect real public questions and answers for the OVO request dataset.

Two public sources are used:

* Stack Overflow's official API: real technical questions plus the accepted
  or highest-voted answer (CC BY-SA 4.0, attribution retained).
* Hacker News "Ask HN" stories and their top-level comments through the
  official Firebase API.

The collector stores the question verbatim and the answer verbatim. It does
not log in, scrape private pages, or call a platform without a published API.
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
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks" / "datasets" / "real-requests"
UA = "ovo-eval-request-collector/1.0"
COLLECTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def get_json(url: str, timeout: int = 20, retries: int = 2) -> Dict[str, Any]:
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
    value = re.sub(r"<code>(.*?)</code>",
                   lambda m: "`" + m.group(1) + "`", value, flags=re.S)
    value = re.sub(r"<li>", "\n- ", value)
    value = re.sub(r"<br\s*/?>", "\n", value)
    value = re.sub(r"</p>", "\n\n", value)
    value = TAG_RE.sub("", value)
    value = unescape(value)
    return WS_RE.sub(" ", value).strip()


def so_search(query: str, capability: str, product: str, limit: int = 5) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode({
        "order": "desc", "sort": "votes", "q": query, "site": "stackoverflow",
        "filter": "withbody", "pagesize": limit, "accepted": "True",
    })
    payload = get_json("https://api.stackexchange.com/2.3/search/advanced?" + params)
    rows = []
    for item in payload.get("items", []):
        question_id = item.get("question_id")
        if not question_id or not item.get("is_answered"):
            continue
        answers = get_json(
            "https://api.stackexchange.com/2.3/questions/%s/answers?" % question_id +
            urllib.parse.urlencode({"order": "desc", "sort": "votes",
                                    "site": "stackoverflow", "filter": "withbody"}))
        items = answers.get("items", [])
        if not items:
            continue
        accepted = next((answer for answer in items if answer.get("is_accepted")), None)
        answer = accepted or items[0]
        rows.append({
            "record_id": "so:%s" % question_id,
            "product": product,
            "capability": capability,
            "source_type": "stackoverflow",
            "source_url": item.get("link"),
            "title": clean_html(item.get("title", "")),
            "question": clean_html(item.get("body", "")),
            "answer": clean_html(answer.get("body", "")),
            "answer_author": (answer.get("owner") or {}).get("display_name"),
            "answer_score": answer.get("score"),
            "accepted": bool(answer.get("is_accepted")),
            "question_score": item.get("score"),
            "answer_count": item.get("answer_count"),
            "created_at": datetime.fromtimestamp(item.get("creation_date", 0), tz=timezone.utc).isoformat(),
            "collected_at": COLLECTED_AT,
            "license": item.get("content_license"),
            "query": query,
        })
        time.sleep(0.4)
    return rows


def hn_ask(query: str, capability: str, product: str, limit: int = 4) -> List[Dict[str, Any]]:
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
        for kid in (item.get("kids") or [])[:3]:
            comment = get_json("https://hacker-news.firebaseio.com/v0/item/%s.json" % kid)
            if comment and comment.get("text"):
                comments.append({
                    "author": comment.get("by"),
                    "text": clean_html(comment.get("text")),
                    "score": None,
                })
        rows.append({
            "record_id": "hn-ask:%s" % story_id,
            "product": product,
            "capability": capability,
            "source_type": "ask_hn",
            "source_url": "https://news.ycombinator.com/item?id=%s" % story_id,
            "title": item.get("title", ""),
            "question": clean_html(item.get("text") or item.get("title", "")),
            "answer": "\n\n".join(comment["text"] for comment in comments),
            "answer_author": ", ".join(comment["author"] or "" for comment in comments),
            "answer_score": None,
            "accepted": False,
            "question_score": item.get("score"),
            "answer_count": item.get("descendants"),
            "created_at": datetime.fromtimestamp(item.get("time", 0), tz=timezone.utc).isoformat(),
            "collected_at": COLLECTED_AT,
            "license": "public HN content",
            "query": query,
        })
        time.sleep(0.3)
    return rows


QUERIES = {
    "askovo": {
        "ASK-C01": ["validate product idea", "product market fit"],
        "ASK-C02": ["user research hypothesis", "customer discovery"],
        "ASK-C03": ["market size estimate", "TAM SAM SOM"],
        "ASK-C04": ["competitor analysis", "competitive research"],
        "ASK-C05": ["user needs analysis", "jobs to be done"],
        "ASK-C06": ["user interview questions", "customer interview"],
        "ASK-C07": ["willingness to pay survey", "pricing research"],
        "ASK-C08": ["MVP validation", "prototype testing"],
        "ASK-C09": ["churn analysis", "customer churn"],
        "ASK-C10": ["product research process", "continuous discovery"],
    },
    "growovo": {
        "GRO-C01": ["go to market strategy", "GTM plan"],
        "GRO-C02": ["first users startup", "find early adopters"],
        "GRO-C03": ["market monitoring", "competitor monitoring"],
        "GRO-C04": ["community building", "developer community"],
        "GRO-C05": ["SEO audit", "generative engine optimization"],
        "GRO-C06": ["MCP server", "Model Context Protocol"],
        "GRO-C07": ["landing page conversion", "conversion rate optimization"],
        "GRO-C08": ["user onboarding", "activation rate"],
        "GRO-C09": ["user retention", "churn prevention"],
        "GRO-C10": ["growth marketing", "growth experiments"],
    },
    "verovo": {
        "VER-C01": ["OpenAI API cost", "API usage cost"],
        "VER-C02": ["invoice reconciliation", "billing reconciliation"],
        "VER-C03": ["token usage cost", "LLM cost tracking"],
        "VER-C04": ["LLM cost comparison", "model price comparison"],
        "VER-C05": ["AI ROI", "AI cost benefit"],
        "VER-C06": ["budget alert", "cloud budget"],
        "VER-C07": ["API cost anomaly", "cloud bill spike"],
        "VER-C08": ["billing dispute", "cloud billing dispute"],
        "VER-C09": ["AI vendor procurement", "vendor cost comparison"],
        "VER-C10": ["FinOps AI", "cloud cost optimization"],
    },
    "folovo": {
        "FOL-C01": ["AI news summary", "news briefing"],
        "FOL-C02": ["article analysis", "critical reading"],
        "FOL-C03": ["blog topic research", "content research"],
        "FOL-C04": ["write blog post", "technical writing"],
        "FOL-C05": ["writing style", "find writing voice"],
        "FOL-C06": ["edit draft", "copy editing"],
        "FOL-C07": ["repurpose content", "content distribution"],
        "FOL-C08": ["presentation slides", "slide deck"],
        "FOL-C09": ["research report", "industry report"],
        "FOL-C10": ["newsletter content", "content calendar"],
    },
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    for product, capabilities in QUERIES.items():
        for capability, queries in capabilities.items():
            for query in queries:
                print("%s %s SO :: %s" % (product, capability, query), flush=True)
                try:
                    rows.extend(so_search(query, capability, product, 3))
                except Exception as exc:  # noqa: BLE001
                    print("  WARN SO %s" % exc, flush=True)
                print("%s %s HN :: %s" % (product, capability, query), flush=True)
                try:
                    rows.extend(hn_ask(query, capability, product, 2))
                except Exception as exc:  # noqa: BLE001
                    print("  WARN HN %s" % exc, flush=True)
    seen = {}
    for row in rows:
        seen[row["record_id"]] = row
    rows = sorted(seen.values(), key=lambda item: (item["product"], item["capability"],
                                                   item["source_type"], item["record_id"]))
    path = OUT / "public-qa.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print("wrote %d public Q&A records to %s" % (len(rows), path), flush=True)


if __name__ == "__main__":
    main()
