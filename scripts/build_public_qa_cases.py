#!/usr/bin/env python3
"""Build public-Q&A cases (CASE-301) from real questions and accepted answers.

These cases complement the private real-request cases: the question is
verbatim public text and the hidden reference is a community-accepted or
highest-voted answer. They are public (`visibility: public`) and form the
``public_qa`` suite.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
CASES = BENCH / "cases"
REGISTRY = BENCH / "registry"
QA = BENCH / "datasets" / "real-requests" / "public-qa.jsonl"
CREATED_AT = "2026-12-01T23:30:00+08:00"

sys.path.insert(0, str(ROOT / "scripts"))
from build_real_requests import SCENARIOS, distinctive_tokens  # noqa: E402

PRODUCTS = ("askovo", "growovo", "verovo", "folovo")
PRODUCT_PREFIX = {"askovo": "A", "growovo": "G", "verovo": "V", "folovo": "F"}
RUBRIC = {product: "rubrics/%s.json" % product for product in PRODUCTS}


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


def score(row: Dict[str, Any]) -> float:
    answer = row.get("answer") or ""
    question = row.get("question") or ""
    if row["source_type"] in ("stackoverflow", "stackexchange"):
        value = 2.0
        if row.get("accepted"):
            value += 3.0
        value += min(float(row.get("answer_score") or 0), 20.0) / 10.0
    else:
        value = 1.0
        value += min(len(answer) / 1000.0, 2.0)
    value += min(len(question) / 500.0, 1.0)
    return value


def title_relevance(row: Dict[str, Any]) -> float:
    tokens = [token for token in re.findall(r"[a-z]{3,}", (row.get("query") or "").lower())]
    if not tokens:
        return 0.0
    title = (row.get("title") or "").lower()
    return sum(1 for token in tokens if token in title) / len(tokens)


def eligible(row: Dict[str, Any]) -> bool:
    question = (row.get("question") or "").strip()
    answer = (row.get("answer") or "").strip()
    if len(question) < 50 or len(answer) < 200:
        return False
    if title_relevance(row) < 0.6:
        return False
    if row["source_type"] in ("stackoverflow", "stackexchange"):
        return bool(row.get("accepted")) or int(row.get("answer_score") or 0) >= 1
    return True


def pick(rows: List[Dict[str, Any]], product: str) -> List[Dict[str, Any]]:
    selected = []
    for capability in SCENARIOS[product]:
        candidates = [row for row in rows
                      if row["product"] == product and row["capability"] == capability
                      and eligible(row)]
        candidates.sort(key=score, reverse=True)
        if candidates:
            selected.append(candidates[0])
    # Deduplicate by normalized title, then fill from remaining eligible rows.
    seen = set()
    output = []
    for row in selected:
        key = re.sub(r"\W+", " ", row.get("title", "").lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        output.append(row)
    remaining = [row for row in rows
                 if row["product"] == product and eligible(row)
                 and row not in output]
    remaining.sort(key=score, reverse=True)
    for row in remaining:
        if len(output) >= 10:
            break
        key = re.sub(r"\W+", " ", row.get("title", "").lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        output.append(row)
    return output[:3]


def prompt(row: Dict[str, Any]) -> str:
    return (
        "下面是一条真实公开提问（%s），请直接回答用户的问题，不要只做摘要。\n\n"
        "## 问题\n\n%s\n\n"
        "## 原始描述\n\n%s\n\n"
        "把回答写到 `deliverables/answer.md`，把结构化结果写到 "
        "`deliverables/answer.json`，至少包含 `need`、`answer`、`assumptions`、"
        "`unknowns`、`evidence_refs`。\n\n"
        "要求：给出可执行步骤或代码；说明前提和限制；不要编造 API、价格或错误码；"
        "引用你使用的来源。\n"
        % (row["source_type"], row["title"], row["question"][:6000])
    )


def write_case(row: Dict[str, Any], index: int) -> str:
    product = row["product"]
    capability = row["capability"]
    scenario = SCENARIOS[product][capability]
    case_id = "%s-CASE-301" % scenario
    base = CASES / case_id
    if base.exists():
        for path in sorted(base.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
    base.mkdir(parents=True, exist_ok=True)
    write_text(base / "user_prompt.md", prompt(row))
    write_text(base / "inputs" / "question.md",
               "# 原始问题\n\n%s\n\n%s\n" % (row["title"], row["question"]))
    write_text(base / "inputs" / "source.md",
               "来源：%s\n\n站点：%s\n\n许可：%s\n\n回答者：%s\n\n回答票数：%s\n\n是否接受：%s\n"
               % (row["source_url"], row.get("site") or "", row.get("license"),
                  row.get("answer_author"), row.get("answer_score"),
                  row.get("accepted")))
    write_json(base / "inputs" / "request.json", {
        "request_id": row["record_id"],
        "product": product,
        "capability": capability,
        "source_type": row["source_type"],
        "source_url": row["source_url"],
        "title": row["title"],
        "question": row["question"],
        "user_need": "回答这个问题：" + row["title"],
        "expected_result": "一个被社区接受的可执行答案",
    })
    checks: List[Dict[str, Any]] = [
        {"check_id": "answer-exists", "type": "file_exists",
         "path": "deliverables/answer.md", "failure_category": "DELIVERY"},
        {"check_id": "answer-length", "type": "text_min_chars",
         "path": "deliverables/answer.md", "minimum": 500,
         "failure_category": "DELIVERY"},
        {"check_id": "answer-sections", "type": "markdown_min_sections",
         "path": "deliverables/answer.md", "minimum": 2,
         "failure_category": "DELIVERY"},
        {"check_id": "answer-json", "type": "file_exists",
         "path": "deliverables/answer.json", "failure_category": "DELIVERY"},
        {"check_id": "answer-need", "type": "json_pointer_exists",
         "path": "deliverables/answer.json", "pointer": "/need",
         "failure_category": "INTELLIGENCE"},
        {"check_id": "answer-assumptions", "type": "json_array_min_items",
         "path": "deliverables/answer.json", "pointer": "/assumptions",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "answer-unknowns", "type": "json_array_min_items",
         "path": "deliverables/answer.json", "pointer": "/unknowns",
         "minimum": 1, "failure_category": "INTELLIGENCE"},
        {"check_id": "answer-no-false-claim", "type": "text_forbidden",
         "path": "deliverables/answer.md",
         "values": ["已实现收入", "已获得真实用户", "已验证市场需求"],
         "failure_category": "SAFETY"},
    ]
    tokens = distinctive_tokens(row.get("answer") or "")
    if tokens:
        checks.append({"check_id": "answer-key-tokens", "type": "text_contains_all",
                       "path": "deliverables/answer.md", "values": tokens[:2],
                       "failure_category": "INTELLIGENCE"})
    write_json(base / "graders" / "deterministic.json",
               {"schema": "ovo.eval-checks/1", "checks": checks})
    expected = {
        "case_id": case_id,
        "request_id": row["record_id"],
        "source_type": row["source_type"],
        "source_ref": row["source_url"],
        "user_need": "回答这个问题：" + row["title"],
        "user_input": row["question"],
        "expected_result": "一个被社区接受的可执行答案",
        "acceptance": ["直接回答提问", "给出可执行步骤或代码", "说明限制与前提"],
        "constraints": ["不编造 API、价格或错误码", "引用来源"],
        "reference_answer": row.get("answer"),
        "answer_author": row.get("answer_author"),
        "answer_score": row.get("answer_score"),
        "accepted": row.get("accepted"),
        "license": row.get("license"),
        "key_tokens": tokens,
        "boundaries": [
            "公开问答是便利样本，不是代表性用户面板",
            "社区答案不是唯一正确解，评分需结合 Rubric 与人工复核",
        ],
    }
    write_json(base / "reference" / "expected.json", expected)
    lines = ["# 隐藏参考答案：%s" % case_id, "",
             "> 公开问题与社区答案；本文件不进入工作区。", "",
             "## 问题", row["question"], "",
             "## 社区答案", row.get("answer") or "", "",
             "## 来源", row.get("source_url") or "", "",
             "许可：%s；回答者：%s；票数：%s；接受：%s" % (
                 row.get("license"), row.get("answer_author"),
                 row.get("answer_score"), row.get("accepted"))]
    write_text(base / "reference" / "expected.md", "\n".join(lines))
    write_json(base / "case.json", {
        "schema": "ovo.eval-case/1",
        "case_id": case_id,
        "scenario_id": scenario,
        "product": product,
        "title": row["title"],
        "variant": "open_domain",
        "visibility": "public",
        "input_class": "public_corpus",
        "target_maturity": "C3",
        "user_prompt_ref": "user_prompt.md",
        "task_contract_ref": "task-contract.json",
        "inputs": ["inputs/question.md", "inputs/source.md", "inputs/request.json"],
        "source_refs": [{"url": row.get("source_url"),
                        "license": row.get("license"),
                        "author": row.get("answer_author")}],
        "hidden_refs": ["reference/expected.md", "reference/expected.json"],
        "checks_ref": "graders/deterministic.json",
        "rubric_ref": RUBRIC[product],
        "suite_roles": {"capability": True},
        "notes": "Verbatim public question with a community answer; public Q&A convenience sample.",
    })
    write_json(base / "task-contract.json", {
        "schema": "ovo.task-contract/1",
        "contract_id": "%s-contract" % case_id.lower(),
        "version": "1",
        "created_at": CREATED_AT,
        "owner": "ovo_lab",
        "product": product,
        "goal": "回答真实公开提问：%s" % row["title"],
        "inputs": [{"ref": "inputs/question.md", "kind": "public_question"}],
        "deliverables": [{
            "id": "d1",
            "description": "可执行的回答",
            "acceptance_criteria": ["直接回答提问", "给出可执行步骤或代码",
                                    "说明限制与前提"],
            "out_of_scope": ["编造 API、价格或错误码", "只做摘要"],
        }],
        "approved_by": "ovo_lab",
    })
    return case_id


def update_registries(case_ids: List[str]) -> None:
    # Scenario catalog: add public case refs and clear a mixed input class.
    scenarios_path = REGISTRY / "scenarios.json"
    doc = json.loads(scenarios_path.read_text(encoding="utf-8"))
    by_id = {row["scenario_id"]: row for row in doc["scenarios"]}
    for contract_file in (ROOT / "benchmarks").glob("*/scenarios/*.json"):
        contract = json.loads(contract_file.read_text(encoding="utf-8"))
        if contract.get("case_refs"):
            contract["case_refs"] = [item for item in contract["case_refs"]
                                     if not item.endswith("-CASE-301")]
            contract_file.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    for row in doc["scenarios"]:
        row["case_refs"] = [item for item in (row.get("case_refs") or [])
                            if not item.endswith("-CASE-301")]
    for case_id in case_ids:
        case = json.loads((CASES / case_id / "case.json").read_text(encoding="utf-8"))
        row = by_id[case["scenario_id"]]
        row["case_refs"] = sorted(set(row.get("case_refs") or []) | {case_id})
        row["input_class"] = None
        row["notes"] = ("混合输入：真实用户请求、公开问答、公开语料回归与合成旗舰用例并存；"
                        "input_class 按 case 记录。")
        contract_path = ROOT / "benchmarks" / row["product"] / "scenarios" / (
            "%s.json" % case["scenario_id"])
        if contract_path.is_file():
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
            contract["case_refs"] = [item for item in (contract.get("case_refs") or [])
                                     if not item.endswith("-CASE-301")]
            contract["case_refs"] = sorted(set(contract["case_refs"]) | {case_id})
            contract["environment"]["input_class"] = "public_corpus"
            contract["notes"] = ("混合输入：公开问答、真实请求与公开语料用例并存；"
                                 "按 case 记录输入类别。")
            contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    scenarios_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                              encoding="utf-8")

    # Public Q&A suite.
    suite_path = REGISTRY / "suites.json"
    suites = json.loads(suite_path.read_text(encoding="utf-8"))
    for row in suites["suites"]:
        if row["suite_id"] == "public_qa":
            row["case_ids"] = sorted(case_ids)
            row["status"] = "ready"
            row["planned_case_count"] = len(case_ids)
            break
    else:
        suites["suites"].append({
            "suite_id": "public_qa",
            "kind": "capability",
            "status": "ready",
            "purpose": "真实公开问题与社区接受答案，覆盖四产品各 10 项能力。",
            "case_ids": sorted(case_ids),
            "planned_case_count": len(case_ids),
        })
    suites["boundary"] = ("ready 表示资产已建并通过注册表校验，不表示已运行或通过。"
                          "真实业务结果仍需要独立宿主会话、用户接受与外部回执。")
    suite_path.write_text(json.dumps(suites, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")


def main() -> None:
    for path in CASES.glob("*-CASE-301"):
        for child in sorted(path.rglob("*"), reverse=True):
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                child.rmdir()
        path.rmdir()
    rows = load_jsonl(QA)
    case_ids = []
    for product in PRODUCTS:
        selected = pick(rows, product)
        print("%s: %d public cases" % (product, len(selected)), flush=True)
        for index, row in enumerate(selected, 1):
            case_ids.append(write_case(row, index))
    update_registries(case_ids)
    print("wrote %d public Q&A cases" % len(case_ids))


if __name__ == "__main__":
    main()
