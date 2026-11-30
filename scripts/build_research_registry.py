#!/usr/bin/env python3
"""Build the family research-source registry.

Askovo owns the registry. Its platform catalog is the primary source of truth;
Folovo and Growovo add the sources they actually collect from. The script never
enables a blocked Askovo entry and never invents an access mode.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

REVIEWED_AT = "2026-11-30"
REVIEW_AFTER = "2027-02-28"

ACCESS_MODES = {
    "official_api", "authorized_export", "cdp_visible_page", "rss", "manual",
    "archive", "public_endpoints", "research_api", "licensed_provider",
    "licensed_panel", "first_party", "certified_lab", "seller_api",
    "associates_api", "historical_archive", "historical_dataset",
}

FOLOVO = {
    "aihot": {
        "name": "AIHOT", "platform": "aihot", "access_modes": ["public_endpoints"],
        "official": False, "bulk": "limited",
        "license_terms": "AIHOT terms: personal research and internal use are free; external commercial products, client delivery, research reports, databases, plugins and RAG services require written authorization.",
        "bias": "Curated Chinese AI news; selection and scoring are not published.",
    },
    "radar": {
        "name": "AI News Radar", "platform": "radar", "access_modes": ["public_endpoints"],
        "official": False, "bulk": "yes",
        "license_terms": "Check AI News Radar terms; the archive republishes third-party media.",
        "bias": "AI-news archive; source mix is not a population sample.",
    },
    "reports": {
        "name": "AIHOT 日报归档", "platform": "aihot-reports", "access_modes": ["archive"],
        "official": False, "bulk": "limited",
        "license_terms": "AIHOT daily archive terms apply.",
        "bias": "Daily digest selection, not a complete record.",
    },
    "rss": {
        "name": "中文/英文 RSS", "platform": "rss", "access_modes": ["rss"],
        "official": False, "bulk": "yes",
        "license_terms": "Each feed's own terms; custom feeds are user-supplied.",
        "bias": "Publisher mix chosen by the user; not representative.",
    },
    "arxiv": {
        "name": "arXiv", "platform": "arxiv", "access_modes": ["research_api"],
        "official": True, "bulk": "yes",
        "license_terms": "arXiv API terms and metadata license apply.",
        "bias": "Preprints; not peer-reviewed and not market evidence.",
    },
    "hn": {
        "name": "Hacker News", "platform": "hackernews", "access_modes": ["official_api"],
        "official": True, "bulk": "limited",
        "license_terms": "Hacker News API terms apply.",
        "bias": "Technical community skew; votes are attention, not demand.",
    },
}

GROWOVO = {
    "x": {
        "name": "X", "access_modes": ["official_api", "cdp_visible_page"],
        "official": True, "bulk": "limited",
        "license_terms": "X terms; account quotas and publishing cadence stay in Growovo.",
        "bias": "Growth-observed sample; not research-representative.",
    },
    "reddit": {
        "name": "Reddit", "access_modes": ["official_api", "cdp_visible_page"],
        "official": True, "bulk": "limited",
        "license_terms": "Reddit API terms; promotional rules vary by venue.",
        "bias": "Subreddit self-selection; venue rules differ.",
    },
    "hackernews": {
        "name": "Hacker News", "access_modes": ["official_api"],
        "official": True, "bulk": "limited",
        "license_terms": "Hacker News API terms.",
        "bias": "Technical community skew.",
    },
    "github": {
        "name": "GitHub", "access_modes": ["official_api", "authorized_export"],
        "official": True, "bulk": "yes",
        "license_terms": "GitHub API terms; repository licenses still apply.",
        "bias": "OSS self-selection; stars are attention, not demand.",
    },
    "linkedin": {
        "name": "LinkedIn", "access_modes": ["cdp_visible_page"],
        "official": False, "bulk": "limited",
        "license_terms": "LinkedIn terms; authorized visible pages only.",
        "bias": "Professional self-presentation.",
    },
}


def _joins(values: List[str], fallback: str) -> str:
    cleaned = [str(value).strip() for value in values or [] if str(value).strip()]
    return "; ".join(cleaned) if cleaned else fallback


def askovo_sources(catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
    sources = []
    for item in catalog["platforms"]:
        modes = [mode for mode in item.get("access_modes") or [] if mode in ACCESS_MODES]
        if not modes:
            modes = ["manual"]
        status = {"supported": "supported", "limited": "limited", "blocked": "blocked"}.get(
            item.get("decision"), "historical_only")
        official = bool({"official_api", "first_party", "research_api"} & set(modes))
        bulk = item.get("bulk") if item.get("bulk") in ("yes", "no", "limited", "unknown") else "unknown"
        notes = str(item.get("notes") or "").strip()
        if status == "blocked":
            notes = ("Kept as a reviewed negative example; do not enable. " + notes).strip()
        sources.append({
            "source_id": "askovo.%s" % item["id"],
            "name": item["name"],
            "platform": item["id"],
            "access_modes": modes,
            "official": official,
            "bulk": bulk,
            "license_terms": _joins(item.get("limits"), "See platform terms; redistribution not reviewed"),
            "bias": _joins(item.get("bias"), "Not assessed in the platform catalog"),
            "status": status,
            "product_refs": ["askovo"],
            "source_refs": ["askovo:skills/askovo/assets/platform-catalog.json#%s" % item["id"]],
            "notes": notes,
        })
    return sources


def folovo_sources() -> List[Dict[str, Any]]:
    rows = []
    for key, item in FOLOVO.items():
        rows.append({
            "source_id": "folovo.%s" % key,
            "name": item["name"],
            "platform": item["platform"],
            "access_modes": item["access_modes"],
            "official": item["official"],
            "bulk": item["bulk"],
            "license_terms": item["license_terms"],
            "bias": item["bias"],
            "status": "supported",
            "product_refs": ["folovo"],
            "source_refs": ["folovo:folovo/sources.py#SOURCE_REGISTRY.%s" % key],
            "notes": "Content collection source; facts still need evidence review.",
        })
    return rows


def growovo_sources() -> List[Dict[str, Any]]:
    rows = []
    for key, item in GROWOVO.items():
        rows.append({
            "source_id": "growovo.%s" % key,
            "name": item["name"],
            "platform": key,
            "access_modes": item["access_modes"],
            "official": item["official"],
            "bulk": item["bulk"],
            "license_terms": item["license_terms"],
            "bias": item["bias"],
            "status": "supported",
            "product_refs": ["growovo"],
            "source_refs": ["growovo:core/platform_strategy.py#%s" % key],
            "notes": "Growth execution source; quotas, cadence and publishing stay in Growovo.",
        })
    return rows


def build(askovo: Path, out: Path) -> Dict[str, Any]:
    catalog = json.loads((askovo / "skills/askovo/assets/platform-catalog.json").read_text(encoding="utf-8"))
    sources = askovo_sources(catalog) + folovo_sources() + growovo_sources()
    seen = set()
    for source in sources:
        if source["source_id"] in seen:
            raise SystemExit("duplicate source_id: %s" % source["source_id"])
        seen.add(source["source_id"])
    registry = {
        "schema": "ovo.source-registry/1",
        "owner": "askovo",
        "contributors": ["folovo", "growovo"],
        "updated_at": REVIEWED_AT,
        "review_after": REVIEW_AFTER,
        "sources": sources,
        "notes": "Askovo owns research collection. A blocked entry stays blocked; a limited entry keeps its limits. Product refs mean the source is used by that product, not that its data is canonical evidence.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return registry


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--askovo", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    registry = build(Path(args.askovo).resolve(), Path(args.out))
    print("wrote %s sources to %s" % (len(registry["sources"]), args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
