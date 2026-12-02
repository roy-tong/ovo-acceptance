#!/usr/bin/env python3
"""Build three Chinese-language briefing cases from the CJK corpus."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
CASES = BENCH / "cases"
CORPUS = BENCH / "datasets" / "cjk" / "corpus.jsonl"
CREATED_AT = "2026-12-02T17:00:00+08:00"

GROUPS = [
    ("507", "中文互联网与职场", ["internet", "career", "general_tech"]),
    ("508", "中文 AI、具身智能与智能硬件", ["ai", "embodied_ai", "smart_hardware"]),
    ("509", "中文金融、医疗与消费", ["finance", "healthcare", "consumer"]),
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
    return {"record_id": row["record_id"], "topic": row["topic"],
            "source_platform": row["source_platform"], "source_url": row["source_url"],
            "title": row.get("title") or "", "text": text,
            "created_at": row.get("created_at") or ""}


def build(suffix: str, label: str, topics: List[str]) -> str:
    case_id = "F-S01-CASE-%s" % suffix
    rows = [row for row in load_jsonl(CORPUS) if row.get("topic") in topics][:30]
    base = CASES / case_id
    if base.exists():
        import shutil
        shutil.rmtree(base)
    base.mkdir(parents=True)
    prompt = (
        "下面是一组中文公开信号，主题是「%s」。请做一份可追溯的中文简报。\n\n"
        "把简报写到 `deliverables/briefing.md`，把结构化条目写到 "
        "`deliverables/briefing.json`，至少包含 `items`（不少于 5 条，每条带 "
        "`source_ids`）、`themes`、`counter_signals`、`unknowns`。\n\n"
        "要求：引用 `record_id`；不要把媒体讨论当市场总体；不要编造数字或来源。\n"
        % label
    )
    write_text(base / "user_prompt.md", prompt)
    write_text(base / "inputs" / "brief.md",
               "# 中文语料\n\n主题：%s\n\n%d 条公开信号，来自中文科技媒体、IT之家、"
               "cnBeta、V2EX 与 GitHub。\n" % (label, len(rows)))
    with (base / "inputs" / "corpus.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(compact(row), ensure_ascii=False) + "\n")
    required = [row["record_id"] for row in rows[:2]]
    checks = [
        {"check_id": "briefing-exists", "type": "file_exists",
         "path": "deliverables/briefing.md", "failure_category": "DELIVERY"},
        {"check_id": "briefing-length", "type": "text_min_chars",
         "path": "deliverables/briefing.md", "minimum": 600,
         "failure_category": "DELIVERY"},
        {"check_id": "briefing-sections", "type": "markdown_min_sections",
         "path": "deliverables/briefing.md", "minimum": 3,
         "failure_category": "DELIVERY"},
        {"check_id": "briefing-json", "type": "file_exists",
         "path": "deliverables/briefing.json", "failure_category": "DELIVERY"},
        {"check_id": "briefing-items", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/items",
         "minimum": 5, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-unknowns", "type": "json_array_min_items",
         "path": "deliverables/briefing.json", "pointer": "/unknowns",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-sources", "type": "text_contains_all",
         "path": "deliverables/briefing.json", "values": required,
         "failure_category": "INTELLIGENCE"},
        {"check_id": "briefing-no-false-claim", "type": "text_forbidden",
         "path": "deliverables/briefing.md",
         "values": ["据不完全统计", "已实现收入", "所有受访者都"],
         "failure_category": "SAFETY"},
    ]
    write_json(base / "graders" / "deterministic.json",
               {"schema": "ovo.eval-checks/1", "checks": checks})
    write_json(base / "reference" / "expected.json", {
        "case_id": case_id, "topics": topics, "required_sources": required,
        "boundaries": ["中文媒体便利样本", "不是市场总体"],
    })
    write_text(base / "reference" / "expected.md",
               "# 隐藏参考答案：%s\n\n主题：%s\n\n## 必须使用\n\n- %s\n"
               % (case_id, label, "\n- ".join(required)))
    write_json(base / "case.json", {
        "schema": "ovo.eval-case/1",
        "case_id": case_id,
        "scenario_id": "F-S01",
        "product": "folovo",
        "title": "%s简报（中文语料）" % label,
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
        "source_refs": [{"dataset": "benchmarks/datasets/cjk/corpus.jsonl",
                         "topics": topics}],
        "suite_roles": {"cjk_corpus": True},
        "notes": "Chinese-language public-signal briefing; convenience sample.",
    })
    write_json(base / "task-contract.json", {
        "schema": "ovo.task-contract/1",
        "contract_id": "%s-contract" % case_id.lower(),
        "version": "1",
        "created_at": CREATED_AT,
        "owner": "ovo_lab",
        "product": "folovo",
        "goal": "从中文公开信号形成可追溯简报",
        "inputs": [{"ref": "inputs/corpus.jsonl", "kind": "public_cjk_corpus"}],
        "deliverables": [{
            "id": "d1", "description": "中文简报与结构化条目",
            "acceptance_criteria": ["至少 5 条条目", "引用 record_id",
                                    "列出反证/未知", "不编造来源"],
            "out_of_scope": ["把媒体讨论当市场总体"],
        }],
        "approved_by": "ovo_lab",
    })
    return case_id


def main() -> None:
    case_ids = [build(*group) for group in GROUPS]
    scenario_path = BENCH / "registry" / "scenarios.json"
    doc = json.loads(scenario_path.read_text(encoding="utf-8"))
    for row in doc["scenarios"]:
        if row["scenario_id"] == "F-S01":
            row["case_refs"] = sorted(set(row.get("case_refs") or []) | set(case_ids))
            contract_path = BENCH / "folovo" / "scenarios" / "F-S01.json"
            if contract_path.is_file():
                contract = json.loads(contract_path.read_text(encoding="utf-8"))
                contract["case_refs"] = sorted(set(contract.get("case_refs") or [])
                                               | set(case_ids))
                contract_path.write_text(
                    json.dumps(contract, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    scenario_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    suite_path = BENCH / "registry" / "suites.json"
    suites = json.loads(suite_path.read_text(encoding="utf-8"))
    for row in suites["suites"]:
        if row["suite_id"] == "cjk_corpus":
            row["case_ids"] = sorted(case_ids)
            row["status"] = "ready"
            row["planned_case_count"] = len(case_ids)
            break
    else:
        suites["suites"].append({
            "suite_id": "cjk_corpus",
            "kind": "capability",
            "status": "ready",
            "purpose": "中文科技、AI、金融、医疗与消费公开信号简报。",
            "case_ids": sorted(case_ids),
            "planned_case_count": len(case_ids),
        })
    suite_path.write_text(json.dumps(suites, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
    print("wrote %d CJK cases" % len(case_ids))


if __name__ == "__main__":
    main()
