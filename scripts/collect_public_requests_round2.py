#!/usr/bin/env python3
"""Round-2 public Q&A collection: targeted Stack Exchange sites + Ask HN.

Round 1 used broad full-text queries and returned many off-topic high-vote
questions. Round 2 searches titles on domain-specific Stack Exchange sites
(project management, UX, writing, webmasters, DevOps, freelancing) and adds
targeted Ask HN queries. It writes ``public-qa-round2.jsonl``; merge it with
``public-qa.jsonl`` before rebuilding the request dataset.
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
OUT = ROOT / "benchmarks" / "datasets" / "real-requests"
UA = "ovo-eval-request-collector/1.0"
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

SE_QUERIES = [
    # product, capability, site, title query
    ("askovo", "ASK-C01", "pm.stackexchange.com", "product idea"),
    ("askovo", "ASK-C01", "ux.stackexchange.com", "product idea"),
    ("askovo", "ASK-C02", "pm.stackexchange.com", "hypothesis"),
    ("askovo", "ASK-C02", "ux.stackexchange.com", "user research"),
    ("askovo", "ASK-C03", "pm.stackexchange.com", "market size"),
    ("askovo", "ASK-C04", "pm.stackexchange.com", "competitor"),
    ("askovo", "ASK-C05", "ux.stackexchange.com", "user needs"),
    ("askovo", "ASK-C06", "ux.stackexchange.com", "interview"),
    ("askovo", "ASK-C06", "pm.stackexchange.com", "survey"),
    ("askovo", "ASK-C07", "pm.stackexchange.com", "pricing"),
    ("askovo", "ASK-C07", "freelancing.stackexchange.com", "pricing"),
    ("askovo", "ASK-C08", "ux.stackexchange.com", "prototype"),
    ("askovo", "ASK-C08", "pm.stackexchange.com", "MVP"),
    ("askovo", "ASK-C09", "pm.stackexchange.com", "churn"),
    ("askovo", "ASK-C10", "pm.stackexchange.com", "product discovery"),
    ("growovo", "GRO-C01", "pm.stackexchange.com", "go to market"),
    ("growovo", "GRO-C01", "freelancing.stackexchange.com", "first clients"),
    ("growovo", "GRO-C02", "freelancing.stackexchange.com", "find clients"),
    ("growovo", "GRO-C02", "webmasters.stackexchange.com", "traffic"),
    ("growovo", "GRO-C03", "pm.stackexchange.com", "competitor monitoring"),
    ("growovo", "GRO-C04", "webmasters.stackexchange.com", "community"),
    ("growovo", "GRO-C05", "webmasters.stackexchange.com", "SEO"),
    ("growovo", "GRO-C05", "webmasters.stackexchange.com", "generative engine"),
    ("growovo", "GRO-C07", "webmasters.stackexchange.com", "conversion"),
    ("growovo", "GRO-C08", "ux.stackexchange.com", "onboarding"),
    ("growovo", "GRO-C09", "pm.stackexchange.com", "retention"),
    ("growovo", "GRO-C10", "freelancing.stackexchange.com", "growth"),
    ("verovo", "VER-C01", "devops.stackexchange.com", "cloud cost"),
    ("verovo", "VER-C01", "serverfault.com", "billing"),
    ("verovo", "VER-C02", "serverfault.com", "invoice"),
    ("verovo", "VER-C02", "devops.stackexchange.com", "billing"),
    ("verovo", "VER-C03", "stackoverflow.com", "OpenAI cost"),
    ("verovo", "VER-C03", "devops.stackexchange.com", "cost tracking"),
    ("verovo", "VER-C04", "stackoverflow.com", "LLM cost"),
    ("verovo", "VER-C04", "devops.stackexchange.com", "cost comparison"),
    ("verovo", "VER-C05", "pm.stackexchange.com", "ROI"),
    ("verovo", "VER-C06", "devops.stackexchange.com", "budget"),
    ("verovo", "VER-C06", "serverfault.com", "budget"),
    ("verovo", "VER-C07", "devops.stackexchange.com", "cost anomaly"),
    ("verovo", "VER-C07", "serverfault.com", "bill spike"),
    ("verovo", "VER-C08", "serverfault.com", "billing dispute"),
    ("verovo", "VER-C09", "devops.stackexchange.com", "vendor"),
    ("verovo", "VER-C10", "devops.stackexchange.com", "FinOps"),
    ("verovo", "VER-C10", "serverfault.com", "cost optimization"),
    ("folovo", "FOL-C01", "writing.stackexchange.com", "newsletter"),
    ("folovo", "FOL-C02", "writing.stackexchange.com", "critique"),
    ("folovo", "FOL-C03", "writing.stackexchange.com", "topic"),
    ("folovo", "FOL-C04", "writing.stackexchange.com", "blog"),
    ("folovo", "FOL-C05", "writing.stackexchange.com", "style"),
    ("folovo", "FOL-C05", "writing.stackexchange.com", "voice"),
    ("folovo", "FOL-C06", "writing.stackexchange.com", "editing"),
    ("folovo", "FOL-C06", "writing.stackexchange.com", "copyediting"),
    ("folovo", "FOL-C07", "writing.stackexchange.com", "repurpose"),
    ("folovo", "FOL-C08", "writing.stackexchange.com", "presentation"),
    ("folovo", "FOL-C09", "writing.stackexchange.com", "report"),
    ("folovo", "FOL-C10", "writing.stackexchange.com", "content calendar"),
]

HN_QUERIES = [
    ("askovo", "ASK-C01", "validate idea"),
    ("askovo", "ASK-C02", "user research"),
    ("askovo", "ASK-C03", "market size"),
    ("askovo", "ASK-C05", "user needs"),
    ("askovo", "ASK-C06", "survey"),
    ("askovo", "ASK-C10", "product discovery"),
    ("growovo", "GRO-C01", "go to market"),
    ("growovo", "GRO-C02", "find users"),
    ("growovo", "GRO-C04", "community"),
    ("growovo", "GRO-C05", "SEO"),
    ("growovo", "GRO-C07", "conversion"),
    ("growovo", "GRO-C08", "onboarding"),
    ("growovo", "GRO-C09", "retention"),
    ("verovo", "VER-C01", "AI cost"),
    ("verovo", "VER-C02", "invoice"),
    ("verovo", "VER-C03", "token cost"),
    ("verovo", "VER-C04", "model cost"),
    ("verovo", "VER-C06", "cloud budget"),
    ("verovo", "VER-C07", "bill spike"),
    ("verovo", "VER-C08", "billing dispute"),
    ("verovo", "VER-C09", "vendor"),
    ("verovo", "VER-C10", "FinOps"),
    ("folovo", "FOL-C01", "newsletter"),
    ("folovo", "FOL-C04", "blog"),
    ("folovo", "FOL-C05", "writing style"),
    ("folovo", "FOL-C06", "editing"),
    ("folovo", "FOL-C09", "report"),
    ("folovo", "FOL-C10", "content calendar"),
]

SITE_ROLE = {
    "pm.stackexchange.com": "项目经理",
    "ux.stackexchange.com": "UX 研究者",
    "writing.stackexchange.com": "写作者",
    "webmasters.stackexchange.com": "网站运营",
    "devops.stackexchange.com": "DevOps 工程师",
    "serverfault.com": "系统管理员",
    "freelancing.stackexchange.com": "独立从业者",
    "stackoverflow.com": "开发者",
}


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
                time.sleep(3 + attempt * 3)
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


def se_search(product: str, capability: str, site: str,
              title: str, limit: int = 3) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode({
        "order": "desc", "sort": "votes", "title": title, "site": site,
        "filter": "withbody", "pagesize": limit,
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
                                    "site": site, "filter": "withbody"}))
        items = answers.get("items", [])
        if not items:
            continue
        accepted = next((answer for answer in items if answer.get("is_accepted")), None)
        answer = accepted or items[0]
        rows.append({
            "record_id": "%s:%s" % (site.split(".")[0], question_id),
            "product": product,
            "capability": capability,
            "source_type": "stackexchange",
            "site": site,
            "source_url": item.get("link"),
            "title": clean_html(item.get("title", "")),
            "question": clean_html(item.get("body", "")),
            "answer": clean_html(answer.get("body", "")),
            "answer_author": (answer.get("owner") or {}).get("display_name"),
            "answer_score": answer.get("score"),
            "accepted": bool(answer.get("is_accepted")),
            "question_score": item.get("score"),
            "answer_count": item.get("answer_count"),
            "tags": item.get("tags") or [],
            "created_at": datetime.fromtimestamp(item.get("creation_date", 0),
                                                tz=timezone.utc).isoformat(),
            "collected_at": NOW,
            "license": item.get("content_license"),
            "query": title,
            "user_role": SITE_ROLE.get(site, "社区用户"),
        })
        time.sleep(0.3)
    return rows


def hn_ask(product: str, capability: str, query: str,
           limit: int = 3) -> List[Dict[str, Any]]:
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
    for product, capability, site, title in SE_QUERIES:
        print("SE %s %s %s :: %s" % (product, capability, site, title), flush=True)
        try:
            rows.extend(se_search(product, capability, site, title))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    for product, capability, query in HN_QUERIES:
        print("HN %s %s :: %s" % (product, capability, query), flush=True)
        try:
            rows.extend(hn_ask(product, capability, query))
        except Exception as exc:  # noqa: BLE001
            print("  WARN %s" % exc, flush=True)
    seen = {row["record_id"]: row for row in rows}
    rows = sorted(seen.values(), key=lambda row: (row["product"], row["capability"],
                                                  row["source_type"], row["record_id"]))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "public-qa-round2.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print("wrote %d round-2 records to %s" % (len(rows), path), flush=True)


if __name__ == "__main__":
    main()
