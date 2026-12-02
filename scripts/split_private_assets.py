#!/usr/bin/env python3
"""Split private eval assets out of the public benchmark tree.

Moves private cases to ``benchmarks-private/cases``, splits request data into
public and private files, removes private references from public suites and
scenario contracts, and writes a private suite catalog.

Run from ``ovo-lab``:

    python3 scripts/split_private_assets.py --apply
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
PRIVATE = ROOT / "benchmarks-private"
CASES = BENCH / "cases"
REAL = BENCH / "datasets" / "real-requests"
PRIVATE_REAL = PRIVATE / "datasets" / "real-requests"

ABSOLUTE = re.compile(r"(/Users/|/home/|[A-Za-z]:\\|/private/)")


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def redact(value: Any) -> Any:
    if isinstance(value, str):
        return ABSOLUTE.sub("<redacted-local-path>", value)
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


def private_cases() -> List[Path]:
    paths = []
    for path in sorted(CASES.glob("*/case.json")):
        doc = load_json(path)
        if doc.get("visibility") == "private" or doc.get("input_class") == "private_case":
            paths.append(path.parent)
    return paths


def move_cases(paths: List[Path]) -> set:
    moved = set()
    for case_dir in paths:
        target = PRIVATE / "cases" / case_dir.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(case_dir), str(target))
        moved.add(case_dir.name)
    return moved


def copy_rubrics() -> None:
    source = BENCH / "rubrics"
    target = PRIVATE / "rubrics"
    target.mkdir(parents=True, exist_ok=True)
    for path in source.glob("*.json"):
        shutil.copy2(path, target / path.name)


def split_requests() -> tuple:
    rows = read_jsonl(REAL / "requests.jsonl")
    private_rows = [row for row in rows if str(row.get("source_type", "")).startswith("private_")]
    public_rows = [row for row in rows if row not in private_rows]
    private_rows = [redact(row) for row in private_rows]
    write_jsonl(REAL / "requests.jsonl", public_rows)
    write_jsonl(PRIVATE_REAL / "requests-private.jsonl", private_rows)

    answers = read_jsonl(REAL / "answers.jsonl")
    private_ids = {row["request_id"] for row in private_rows}
    write_jsonl(REAL / "answers.jsonl",
                [row for row in answers if row["request_id"] not in private_ids])
    write_jsonl(PRIVATE_REAL / "answers-private.jsonl",
                [row for row in answers if row["request_id"] in private_ids])

    needs = read_jsonl(REAL / "needs.jsonl")
    labels = {row["capability"]: row["need"] for row in needs}
    public_needs = build_needs(public_rows, labels)
    private_needs = build_needs(private_rows, labels)
    write_jsonl(REAL / "needs.jsonl", public_needs)
    write_jsonl(PRIVATE_REAL / "needs-private.jsonl", private_needs)
    return public_rows, private_rows


def build_needs(rows: List[Dict[str, Any]], labels: Dict[str, str]) -> List[Dict[str, Any]]:
    grouped: Dict[tuple, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["product"], row["capability"])].append(row)
    output = []
    for (product, capability), items in sorted(grouped.items()):
        items.sort(key=lambda item: (item["source_type"] != "private_case",
                                     item["source_type"] != "private_intent",
                                     -len(item.get("user_input") or "")))
        output.append({
            "need_id": "NEED-%s-%s" % (product.upper(), capability.replace("-", "")),
            "product": product,
            "capability": capability,
            "need": labels.get(capability, capability),
            "frequency": len(items),
            "request_ids": [item["request_id"] for item in items],
            "source_types": sorted({item["source_type"] for item in items}),
            "example_question": items[0].get("question") or "",
            "example_user_input": items[0]["user_input"],
            "example_expected_result": items[0]["expected_result"],
        })
    return output


def update_public_catalog(public_rows: List[Dict[str, Any]], private_ids: set) -> None:
    path = REAL / "catalog.json"
    doc = load_json(path)
    counts = Counter(row["product"] for row in public_rows)
    for entry in doc.get("datasets", []):
        dataset_id = str(entry.get("dataset_id", ""))
        if dataset_id.startswith("real-user-requests-"):
            product = dataset_id.rsplit("-", 1)[-1]
            entry["record_count"] = counts.get(product, 0)
    doc["datasets"] = [entry for entry in doc.get("datasets", [])
                       if entry.get("record_count", 0) > 0]
    doc["case_bindings"] = [row for row in doc.get("case_bindings", [])
                            if row.get("case_id") not in private_ids]
    doc["private_split"] = {
        "private_cases": len(private_ids),
        "private_requests": len(private_ids),
        "private_root": "benchmarks-private",
    }
    write_json(path, doc)
    write_json(PRIVATE_REAL / "manifest.json", {
        "schema": "ovo.eval-dataset/1",
        "dataset_id": "real-user-requests-private",
        "product": "family",
        "collected_at": "2026-12-02",
        "record_count": len(private_ids),
        "corpus_ref": "benchmarks-private/datasets/real-requests/requests-private.jsonl",
        "source_policy": {
            "access": "family real-task registry; curated summaries only",
            "privacy": "private; do not redistribute",
        },
        "notes": "Private real requests; absolute paths redacted.",
    })


def filter_suites(private_ids: set, private_case_rows: List[Dict[str, Any]]) -> None:
    path = BENCH / "registry" / "suites.json"
    doc = load_json(path)
    for suite in doc["suites"]:
        suite["case_ids"] = [case_id for case_id in suite.get("case_ids") or []
                             if case_id not in private_ids]
        if suite["case_ids"]:
            suite["status"] = "ready"
        elif suite["status"] == "ready":
            suite["status"] = "planned"
        suite["planned_case_count"] = len(suite["case_ids"])
    doc["boundary"] = ("ready 表示资产已建并通过注册表校验，不表示已运行或通过。"
                       "私有用例位于 benchmarks-private，不进入公开仓库。")
    write_json(path, doc)

    private_suites = {
        "schema": "ovo.eval-suite-catalog/1",
        "version": "2026-12-02",
        "suites": [
            {"suite_id": "capability_private", "kind": "capability", "status": "ready",
             "purpose": "私有真实请求能力用例；只在 --private-root 下校验。",
             "case_ids": sorted(row["case_id"] for row in private_case_rows
                                if row["case_id"].endswith("-CASE-201")),
             "planned_case_count": sum(1 for row in private_case_rows
                                       if row["case_id"].endswith("-CASE-201"))},
            {"suite_id": "scenario_coverage", "kind": "capability", "status": "ready",
             "purpose": "私有用例补齐的 A/G/V 场景。",
             "case_ids": sorted(row["case_id"] for row in private_case_rows
                                if row["case_id"].endswith("-CASE-401")
                                and not row["case_id"].startswith("LAB-")),
             "planned_case_count": sum(1 for row in private_case_rows
                                       if row["case_id"].endswith("-CASE-401")
                                       and not row["case_id"].startswith("LAB-"))},
            {"suite_id": "cross_product", "kind": "capability", "status": "ready",
             "purpose": "私有 LAB 跨产品场景。",
             "case_ids": sorted(row["case_id"] for row in private_case_rows
                                if row["case_id"].startswith("LAB-")),
             "planned_case_count": sum(1 for row in private_case_rows
                                       if row["case_id"].startswith("LAB-"))},
        ],
        "boundary": "私有套件不进入公开导出；需要 --private-root 校验。",
    }
    write_json(PRIVATE / "registry" / "private-suites.json", private_suites)


def filter_scenarios(private_ids: set, private_case_rows: List[Dict[str, Any]]) -> None:
    path = BENCH / "registry" / "scenarios.json"
    doc = load_json(path)
    private_by_scenario: Dict[str, List[str]] = defaultdict(list)
    for row in private_case_rows:
        private_by_scenario[row["scenario_id"]].append(row["case_id"])
    for row in doc["scenarios"]:
        case_refs = [case_id for case_id in row.get("case_refs") or []
                     if case_id not in private_ids]
        row["case_refs"] = sorted(case_refs)
        if not case_refs:
            row["eval_contract_ref"] = None
            missing = list(row.get("missing") or [])
            note = "公开用例已移至 benchmarks-private"
            if note not in missing:
                missing.append(note)
            row["missing"] = missing
            contract = BENCH / row["product"] / "scenarios" / (
                "%s.json" % row["scenario_id"])
            if contract.exists():
                contract.unlink()
        else:
            contract_path = BENCH / row["product"] / "scenarios" / (
                "%s.json" % row["scenario_id"])
            if contract_path.exists():
                contract = load_json(contract_path)
                contract["case_refs"] = sorted(
                    case_id for case_id in contract.get("case_refs") or []
                    if case_id not in private_ids)
                if contract["case_refs"]:
                    write_json(contract_path, contract)
                else:
                    contract_path.unlink()
                    row["eval_contract_ref"] = None
    write_json(path, doc)

    private_scenarios = {
        "schema": "ovo.eval-scenario-catalog/1",
        "version": "2026-12-02",
        "scenarios": [
            {**row, "case_refs": sorted(private_by_scenario[row["scenario_id"]]),
             "eval_contract_ref": None}
            for row in doc["scenarios"] if row["scenario_id"] in private_by_scenario
        ],
        "boundary": "私有用例的场景视图；不进入公开仓库。",
    }
    write_json(PRIVATE / "registry" / "scenarios-private.json", private_scenarios)


def write_private_readme() -> None:
    text = """# benchmarks-private

私有评测资产。**不要提交、发布或打包进 wheel。**

## 内容

- `cases/`：私有真实请求用例，`visibility: private`、`input_class: private_case`。
- `datasets/real-requests/`：私有请求、答案、需求与 manifest；绝对路径已脱敏。
- `registry/private-suites.json`：私有套件（capability_private / scenario_coverage / cross_product）。
- `registry/scenarios-private.json`：私有用例的场景视图。
- `rubrics/`：私有校验所需的 Rubric 副本。

## 校验

```bash
cd ovo-lab
python3 -m ovo_eval validate --private-root benchmarks-private
```

公开 CI 不读取该目录；私有用例不能进入公开导出、wheel 或对外报告。
"""
    (PRIVATE / "README.md").write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    paths = private_cases()
    print("private cases:", len(paths))
    if not args.apply:
        for path in paths:
            print("  ", path.name)
        return
    PRIVATE.mkdir(parents=True, exist_ok=True)
    copy_rubrics()
    moved = move_cases(paths)
    private_rows = [load_json(path) for path in (PRIVATE / "cases").glob("*/case.json")]
    public_rows, private_requests = split_requests()
    update_public_catalog(public_rows, moved)
    filter_suites(moved, private_rows)
    filter_scenarios(moved, private_rows)
    write_private_readme()
    print("moved %d cases, %d private requests" % (len(moved), len(private_requests)))
    print("public requests:", len(public_rows))


if __name__ == "__main__":
    main()
