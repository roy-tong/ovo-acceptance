#!/usr/bin/env python3
"""Build the first platform pack from Growovo and Folovo source configs.

Run from the repository root:

    python3 scripts/build_platform_pack.py \
        --growovo ../Growovo/代码仓库/Growovo \
        --folovo ../Folovo \
        --out knowledge/platforms

The generated JSON is committed. Re-running is how a review updates values;
the script never edits product repositories.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ACTIVE = {
    "x": {"name": "X"},
    "xiaohongshu": {"name": "小红书"},
    "wechat": {"name": "公众号"},
}
PENDING = ["zhihu", "douyin", "reddit", "hackernews", "linkedin", "blog", "newsletter", "video"]
REVIEWED_AT = "2026-11-30"
REVIEW_AFTER = "2027-02-28"
PACK_VERSION = "2026.11.30"


def _rule(rule_id: str, platform: str, artifact_type: str, scope: str, kind: str,
          value: Dict[str, Any], source_refs: List[str], evidence_status: str,
          overridable: bool, official_limit: bool, statement: str = "",
          action: str = "", intent: List[str] = None, origin: str = "growovo") -> Dict[str, Any]:
    return {
        "schema": "ovo.platform-rule/1",
        "rule_id": rule_id,
        "platform": platform,
        "artifact_type": artifact_type,
        "intent": intent or [],
        "scope": scope,
        "kind": kind,
        "value": value,
        "statement": statement,
        "action": action,
        "source_refs": source_refs,
        "evidence_status": evidence_status,
        "overridable": overridable,
        "official_limit": official_limit,
        "valid_from": "2026-11-22",
        "review_after": REVIEW_AFTER,
        "conflicts": [],
        "origin": origin,
    }


def _growovo_source(platform: str) -> str:
    return {
        "x": "growovo:docs/playbooks/海外/x.md#§5 死路",
        "xiaohongshu": "growovo:docs/playbooks/国内/xiaohongshu.md#§3 官方规矩",
        "wechat": "growovo:docs/playbooks/国内/wechat-official.md#§3 官方规矩",
    }[platform]


def growovo_rules(strategy: Dict[str, Any], platform: str) -> List[Dict[str, Any]]:
    data = strategy[platform]
    limits = data.get("limits") or {}
    rules: List[Dict[str, Any]] = []
    body_min, body_max = limits.get("body_min"), limits.get("body_max")
    if body_max:
        if platform == "x":
            kind, evidence, overridable, official_limit = "official", "official", False, True
            source = "growovo:core/platform_strategy.py#x.limits.body_max"
            statement = "280 是官方 API 单条上限，不是所有客户端的内容上限"
        else:
            kind, evidence, overridable, official_limit = "editorial_default", "pending_revalidation", True, False
            source = _growovo_source(platform)
            statement = "推荐正文长度；不是平台技术上限"
        rules.append(_rule(
            "growovo.%s.limit.body" % platform, platform, "any", "content", kind,
            {"min": int(body_min or 0), "max": int(body_max)},
            [source], evidence, overridable, official_limit, statement=statement))
    title_max = int(limits.get("title_max") or 0)
    if title_max:
        value = {"max": title_max}
        if limits.get("title_ideal"):
            value["ideal"] = limits["title_ideal"]
        rules.append(_rule(
            "growovo.%s.limit.title" % platform, platform, "any", "content",
            "editorial_default", value, [_growovo_source(platform)],
            "pending_revalidation", True, False,
            statement=str(limits.get("title_note") or "")))
    images_max = int(limits.get("images_max") or 0)
    if images_max:
        rules.append(_rule(
            "growovo.%s.limit.images" % platform, platform, "any", "content",
            "editorial_default",
            {"min": int(limits.get("images_min") or 0), "max": images_max},
            [_growovo_source(platform)], "pending_revalidation", True, False,
            statement="配图数量是编辑建议，不是平台强制门槛"))
    hashtag_max = int(limits.get("hashtag_max") or 0)
    if hashtag_max:
        rules.append(_rule(
            "growovo.%s.limit.hashtags" % platform, platform, "any", "content",
            "editorial_default", {"max": hashtag_max}, [_growovo_source(platform)],
            "pending_revalidation", True, False))
    if limits.get("ad_slots"):
        rules.append(_rule(
            "growovo.%s.monetization.ad_slots" % platform, platform, "any", "content",
            "official", limits["ad_slots"], [_growovo_source(platform)],
            "pending_revalidation", True, False,
            statement="广告位门槛随平台规则变化，发布前以后台为准"))
    for gate in data.get("gates") or []:
        if gate.get("scope") != "content":
            continue
        grade = gate.get("grade")
        kind = "official" if grade == "official" else ("experimental" if grade == "lead" else "editorial_default")
        rules.append(_rule(
            "growovo.%s.gate.%s" % (platform, gate["code"]), platform, "any", "content",
            kind, {"level": gate.get("level"), "detector": gate.get("detector")},
            ["growovo:%s" % gate.get("source")],
            "official" if grade == "official" else "pending_revalidation",
            gate.get("level") != "error", False,
            statement=str(gate.get("statement") or ""), action=str(gate.get("fix") or "")))
    return rules


def folovo_rules(profiles: Dict[str, Any], platform: str) -> List[Dict[str, Any]]:
    profile = profiles[platform]
    origin = "folovo"
    source = ["folovo:folovo/platforms.py#PLATFORM_PROFILES.%s" % platform]
    intent = ["editorial_insight"]
    common = dict(artifact_type="any", scope="content", source_refs=source,
                  evidence_status="unverified", overridable=True,
                  official_limit=False, intent=intent, origin=origin)
    rules = [
        _rule("folovo.%s.limit.body" % platform, platform, kind="editorial_default",
              value={"min": profile["min"], "max": profile["max"], "default": profile["default"]},
              statement="Folovo 的编辑默认值；未经平台官方来源核实", **common),
        _rule("folovo.%s.limit.title" % platform, platform, kind="editorial_default",
              value={"max": profile["title_max"]}, statement="编辑默认值", **common),
        _rule("folovo.%s.editorial.tone" % platform, platform, kind="editorial_default",
              value={"tone": profile["tone"]}, **common),
        _rule("folovo.%s.editorial.structure" % platform, platform, kind="editorial_default",
              value={"structure": profile["structure"]}, **common),
        _rule("folovo.%s.editorial.requires" % platform, platform, kind="editorial_default",
              value={"requires": profile["requires"]}, **common),
        _rule("folovo.%s.editorial.forbids" % platform, platform, kind="editorial_default",
              value={"forbids": profile["forbids"]}, **common),
    ]
    if profile.get("paragraph_max"):
        rules.append(_rule("folovo.%s.limit.paragraph" % platform, platform,
                           kind="editorial_default",
                           value={"max": profile["paragraph_max"]}, **common))
    return rules


def _sources_file(platform: str, rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    refs = []
    seen = set()
    for rule in rules:
        for ref in rule["source_refs"]:
            if ref not in seen:
                seen.add(ref)
                refs.append({"source_id": "src-%02d" % (len(refs) + 1),
                             "ref": ref,
                             "kind": "playbook" if "/docs/" in ref else "code"})
    return {"platform": platform, "sources": refs}


def build(growovo: Path, folovo: Path, out: Path) -> Dict[str, Any]:
    sys.path.insert(0, str(growovo))
    from core import platform_strategy  # type: ignore
    sys.path.insert(0, str(folovo))
    from folovo import platforms  # type: ignore

    out.mkdir(parents=True, exist_ok=True)
    platform_entries = []
    all_rules: Dict[str, List[Dict[str, Any]]] = {}
    for platform in ACTIVE:
        rules = growovo_rules(platform_strategy.STRATEGY, platform)
        rules.extend(folovo_rules(platforms.PLATFORM_PROFILES, platform))
        all_rules[platform] = rules
        directory = out / platform
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "rules.json").write_text(
            json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (directory / "sources.json").write_text(
            json.dumps(_sources_file(platform, rules), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        platform_entries.append({
            "platform": platform,
            "name": ACTIVE[platform]["name"],
            "status": "active",
            "rules": "%s/rules.json" % platform,
            "sources": "%s/sources.json" % platform,
            "review_after": REVIEW_AFTER,
        })
    excluded = []
    for platform in ACTIVE:
        excluded.append({"platform": platform, "scope": "execution", "owner": "growovo",
                         "reason": "账号、配额、发布节奏、回读与失败恢复留在 Growovo"})
        excluded.append({"platform": platform, "scope": "growth", "owner": "growovo",
                         "reason": "增长经验、冷启动与变现门槛留在 Growovo，不作为 Folovo 默认"})
    registry = {
        "schema": "ovo.platform-pack/1",
        "pack_version": PACK_VERSION,
        "owner": "folovo",
        "contributors": ["growovo"],
        "reviewed_at": REVIEWED_AT,
        "review_after": REVIEW_AFTER,
        "platforms": platform_entries,
        "pending": [{"platform": name,
                     "reason": "首切片只覆盖 X / 小红书 / 公众号；等真实任务需要时再加入"}
                    for name in PENDING],
        "excluded": excluded,
        "notes": "Growovo 的数值标记为 pending_revalidation；Folovo 的编辑默认值标记为 unverified。两种值都不冒充平台硬限制。",
    }
    (out / "registry.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"registry": registry, "rules": all_rules}


def write_diff(out: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from ovo_content import platforms  # type: ignore
    pack = platforms.load_pack(str(out.parent))
    result = platforms.diff(pack)
    stats = platforms.stats(pack)
    lines = ["# Platform pack diff (2026-11-30)", "",
             "Generated by `scripts/build_platform_pack.py`. Statuses: `same`, `scope_diff`, "
             "`conflict`, `single_source`, `missing_source`.", "",
             "## Counts", ""]
    for key, value in result["counts"].items():
        lines.append("- `%s`: %d" % (key, value))
    lines += ["", "## Rules", "",
              "| platform | topic | status | origins | rule_ids |",
              "| --- | --- | --- | --- | --- |"]
    for row in result["rows"]:
        lines.append("| %s | %s | %s | %s | %s |" % (
            row["platform"], row["topic"], row["status"],
            ",".join(row["origins"]), ", ".join(row["rule_ids"])))
    lines += ["", "## Pack", "", "```json",
              json.dumps(stats, ensure_ascii=False, indent=2), "```", ""]
    (out / "diff-20261130.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--growovo", required=True)
    parser.add_argument("--folovo", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    build(Path(args.growovo).resolve(), Path(args.folovo).resolve(), out)
    write_diff(out)
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
