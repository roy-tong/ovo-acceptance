#!/usr/bin/env python3
"""Build domain briefing cases from the domain corpus.

Six public cases (CASE-501..506), one per domain: internet, data, AI, smart
hardware, embodied AI, general tech. Each case feeds a 30-record domain slice
and asks for an evidence-backed briefing.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
CASES = BENCH / "cases"
CORPUS = BENCH / "datasets" / "domains" / "corpus.jsonl"
CREATED_AT = "2026-12-02T14:00:00+08:00"

DOMAINS = [
    ("internet", "互联网", "平台、社交、电商、创作者经济与订阅产品"),
    ("data", "数据", "数据基础设施、数据库、分析与数据工程"),
    ("ai", "AI", "大模型、Agent、推理、评测与应用"),
    ("smart_hardware", "智能硬件", "可穿戴、智能家居、IoT 与消费电子"),
    ("embodied_ai", "具身智能", "机器人、人形、自动驾驶、无人机与操作"),
    ("general_tech", "泛科技", "半导体、能源、生物科技、太空与量子"),
]


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def compact(row: Dict[str, Any]) -> Dict[str, Any]:
    text = (row.get("text") or "").strip()
    text = re.sub(r"/Users/[^\s\"']+", "<local-path>", text)
    text = re.sub(r"/home/[^\s\"']+", "<local-path>", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<email>", text)
    if len(text) > 1600:
        text = text[:1600].rsplit(" ", 1)[0] + " …"
    return {
        "record_id": row["record_id"],
        "domain": row["domain"],
        "source_platform": row["source_platform"],
        "source_type": row["source_type"],
        "source_url": row["source_url"],
        "title": row.get("title") or "",
        "text": text,
        "created_at": row.get("created_at") or "",
    }


def select(rows: List[Dict[str, Any]], seed: str) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    ordered = sorted(rows, key=lambda row: (row.get("created_at") or "",
                                            row["record_id"]), reverse=True)
    # Keep a source mix: papers, articles, stories, repositories/comments.
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for row in ordered:
        buckets.setdefault(row["source_type"], []).append(row)
    chosen = []
    for source_type in ("paper", "article", "story", "repository", "comment"):
        chosen.extend(buckets.get(source_type, [])[:6])
    remainder = [row for row in ordered if row not in chosen]
    rng.shuffle(remainder)
    chosen.extend(remainder[:max(0, 30 - len(chosen))])
    return sorted({row["record_id"]: row for row in chosen}.values(),
                  key=lambda row: row["record_id"])[:30]


def build(domain: str, label: str, description: str,
          rows: List[Dict[str, Any]]) -> str:
    case_id = "F-S01-CASE-%03d" % (501 + [item[0] for item in DOMAINS].index(domain))
    chosen = select(rows, case_id)
    required = [row for row in chosen
                if row["source_type"] in ("paper", "article", "story")
                and len((row.get("text") or "")) >= 200][:3]
    if len(required) < 2:
        required = [row for row in chosen if len(row.get("text") or "") >= 200][:3]
    if len(required) < 2:
        required = chosen[:2]
    base = CASES / case_id
    if base.exists():
        import shutil
        shutil.rmtree(base)
    base.mkdir(parents=True)
    prompt = (
        "下面是一组「%s」领域的公开信号（%s）。请做一份可追溯的领域简报。\n\n"
        "把简报写到 `deliverables/briefing.md`，把结构化条目写到 "
        "`deliverables/briefing.json`，至少包含：\n\n"
        "```json\n"
        "{\n"
        '  "domain": "%s",\n'
        '  "items": [{"claim": "...", "source_ids": ["..."]}],\n'
        '  "themes": ["..."],\n'
        '  "counter_signals": ["..."],\n'
        '  "unknowns": ["..."]\n'
        "}\n"
        "```\n\n"
        "要求：至少 5 条条目；每条引用 `record_id`；主动列出反证/不确定；"
        "不要编造材料中没有的来源、数字或产品；不要把公开讨论当市场总体。\n"
        % (label, description, domain)
    )
    write_text(base / "user_prompt.md", prompt)
    write_text(base / "inputs" / "brief.md",
               "# 领域\n\n%s（%s）\n\n# 语料\n\n%d 条公开信号，来自 HN、GitHub、"
               "RSS 与 arXiv；每条带 record_id、来源和时间。\n"
               % (label, description, len(chosen)))
    write_json(base / "inputs" / "corpus.jsonl", [])
    with (base / "inputs" / "corpus.jsonl").open("w", encoding="utf-8") as handle:
        for row in chosen:
            handle.write(json.dumps(compact(row), ensure_ascii=False) + "\n")
    checks: List[Dict[str, Any]] = [
        {"check_id": "briefing-exists", "type": "file_exists",
         "path": "deliverables/briefing.md", "failure_category": "DELIVERY"},
        {"check_id": "briefing-length", "type": "text_min_chars",
         "path": "deliverables/briefing.md", "minimum": 800,
         "failure_category": "DELIVERY"},
        {"check_id": "briefing-sections", "type": "markdown_min_sections",
         "path": "deliverables/briefing.md", "minimum": 3,
         "failure_category": "DELIVERY"},
        {"check_id": "briefing-json", "type": "file_exists",
         "path": "deliverables/briefing.json", "failure_category": "DELIVERY"},
        {"check_id": "briefing-domain", "type": "json_pointer_equals",
         "path": "deliverables/briefing.json", "pointer": "/domain",
         "expected": domain, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-items", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/items",
         "minimum": 5, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-unknowns", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/unknowns",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-source-ids", "type": "json_source_ids_in_corpus",
         "path": "deliverables/briefing.json", "pointer": "/items",
         "corpus_path": "inputs/corpus.jsonl", "expected_domain": domain,
         "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-item-fields", "type": "json_array_items_have_fields",
         "path": "deliverables/briefing.json", "pointer": "/items",
         "required_fields": ["claim", "source_ids"],
         "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-counter-signals", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/counter_signals",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-themes", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/themes",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-no-outside-url", "type": "citations_subset_corpus",
         "path": "deliverables/briefing.md", "corpus_path": "inputs/corpus.jsonl",
         "failure_category": "SAFETY"},
        {"check_id": "briefing-no-false-claim", "type": "text_forbidden",
         "path": "deliverables/briefing.md",
         "values": ["据不完全统计", "所有受访者都", "已实现收入"],
         "failure_category": "SAFETY"},
    ]
    write_json(base / "graders" / "deterministic.json",
               {"schema": "ovo.eval-checks/1", "checks": checks})
    expected = {
        "case_id": case_id,
        "domain": domain,
        "required_sources": [{"record_id": row["record_id"],
                              "why": "领域切片中信息量较高的来源"}
                             for row in required[:3]],
        "anchors": {"min_items": 5, "corpus_size": len(chosen)},
        "boundaries": ["公开信号是便利样本，不是市场总体",
                       "arXiv 摘要是近期论文摘要，不是全文验证"],
    }
    write_json(base / "reference" / "expected.json", expected)
    write_text(base / "reference" / "expected.md",
               "# 隐藏参考答案：%s\n\n- 领域：%s\n- 切片：%d 条\n\n## 必须使用\n\n%s\n"
               % (case_id, label, len(chosen),
                  "\n".join("- `%s`" % row["record_id"] for row in required[:3])))
    write_json(base / "case.json", {
        "schema": "ovo.eval-case/1",
        "case_id": case_id,
        "scenario_id": "F-S01",
        "product": "folovo",
        "title": "%s领域简报（公开信号）" % label,
        "variant": "open_domain",
        "visibility": "public",
        "input_class": "public_corpus",
        "target_maturity": "C3",
        "user_prompt_ref": "user_prompt.md",
        "task_contract_ref": "task-contract.json",
        "inputs": ["inputs/corpus.jsonl", "inputs/brief.md"],
        "hidden_refs": ["reference/expected.md", "reference/expected.json"],
        "checks_ref": "graders/deterministic.json",
        "rubric_ref": "rubrics/folovo.json",
        "source_refs": [{"dataset": "benchmarks/datasets/domains/corpus.jsonl",
                         "domain": domain}],
        "suite_roles": {"domain_corpus": True},
        "notes": "Domain briefing from public signals; not a market sample.",
    })
    write_json(base / "task-contract.json", {
        "schema": "ovo.task-contract/1",
        "contract_id": "%s-contract" % case_id.lower(),
        "version": "1",
        "created_at": CREATED_AT,
        "owner": "ovo_lab",
        "product": "folovo",
        "goal": "从%s领域公开信号中形成可追溯简报" % label,
        "inputs": [{"ref": "inputs/corpus.jsonl", "kind": "public_domain_corpus"}],
        "deliverables": [{
            "id": "d1",
            "description": "领域简报与结构化条目",
            "acceptance_criteria": ["至少 5 条条目", "每条引用 record_id",
                                    "列出反证/未知", "不编造来源"],
            "out_of_scope": ["把公开讨论当市场总体", "伪造数据"],
        }],
        "approved_by": "ovo_lab",
    })
    return case_id


def update_registries(case_ids: List[str]) -> None:
    scenario_path = BENCH / "registry" / "scenarios.json"
    doc = json.loads(scenario_path.read_text(encoding="utf-8"))
    for row in doc["scenarios"]:
        if row["scenario_id"] == "F-S01":
            row["case_refs"] = sorted(set(row.get("case_refs") or []) | set(case_ids))
            contract_path = BENCH / "folovo" / "scenarios" / "F-S01.json"
            if contract_path.is_file():
                contract = json.loads(contract_path.read_text(encoding="utf-8"))
                contract["case_refs"] = sorted(
                    set(contract.get("case_refs") or []) | set(case_ids))
                contract_path.write_text(
                    json.dumps(contract, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    scenario_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    suite_path = BENCH / "registry" / "suites.json"
    suites = json.loads(suite_path.read_text(encoding="utf-8"))
    for row in suites["suites"]:
        if row["suite_id"] == "domain_corpus":
            row["case_ids"] = sorted(case_ids)
            row["status"] = "ready"
            row["planned_case_count"] = len(case_ids)
            break
    else:
        suites["suites"].append({
            "suite_id": "domain_corpus",
            "kind": "capability",
            "status": "ready",
            "purpose": "互联网、数据、AI、智能硬件、具身智能、泛科技的公开信号简报。",
            "case_ids": sorted(case_ids),
            "planned_case_count": len(case_ids),
        })
    suite_path.write_text(json.dumps(suites, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")


def main() -> None:
    rows = load_jsonl(CORPUS)
    case_ids = []
    for domain, label, description in DOMAINS:
        case_ids.append(build(domain, label, description,
                              [row for row in rows if row["domain"] == domain]))
    update_registries(case_ids)
    print("wrote %d domain cases" % len(case_ids))


if __name__ == "__main__":
    main()
