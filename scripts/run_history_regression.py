#!/usr/bin/env python3
"""Run the private history-regression suite against the current products.

The harness does not emulate a host agent. It calls the shipped CLI or the
same deterministic function the CLI uses, writes the product output into a
workspace, then grades it with ``ovo_eval.graders.grade_run``. No external
write, no mailbox access and no platform collection happens here.

Run:
    python3 scripts/run_history_regression.py --out /tmp/history-regression
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent
PRIVATE = ROOT / "benchmarks-private"
CASES = PRIVATE / "cases"
ASKOVO = FAMILY / "Askovo"
ASKOVO_CLI = ASKOVO / "skills/askovo/scripts/askovo.py"
GROWOVO = FAMILY / "Growovo/代码仓库/Growovo"
FOLOVO = FAMILY / "Folovo"
SUMMARY_ROOT = (FAMILY / "ai输出/ovo-真实任务资产库/runs")

sys.path.insert(0, str(ROOT))
from ovo_eval import graders  # noqa: E402


def run(argv: list[str], cwd: Path, *, input_text: str | None = None,
        env: dict[str, str] | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    merged = dict(os.environ)
    merged.update(env or {})
    return subprocess.run(argv, cwd=str(cwd), text=True, input=input_text,
                          capture_output=True, timeout=timeout, env=merged)


def run_json(argv: list[str], cwd: Path, **kwargs) -> dict:
    done = run(argv, cwd, **kwargs)
    if done.returncode != 0:
        raise RuntimeError("%s failed (%d): %s\n%s"
                           % (" ".join(argv), done.returncode, done.stdout, done.stderr))
    text = done.stdout.strip()
    start = text.find("{")
    if start < 0:
        raise RuntimeError("no JSON in output: %s" % text)
    return json.loads(text[start:])


def product_script(repo: Path, body: str, work: Path, *, env: dict[str, str] | None = None) -> dict:
    script = work / ("probe-%d.py" % len(list(work.glob("probe-*.py"))))
    script.write_text(body, encoding="utf-8")
    merged = {"PYTHONPATH": str(repo) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    merged.update(env or {})
    done = run([sys.executable, str(script)], repo, env=merged, timeout=180)
    if done.returncode != 0:
        raise RuntimeError("probe failed: %s\n%s" % (done.stdout, done.stderr))
    text = done.stdout.strip()
    start = text.find("{")
    if start < 0:
        raise RuntimeError("probe did not return JSON: %s" % text)
    return json.loads(text[start:])


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Askovo
# --------------------------------------------------------------------------- #

def askovo_import_case(case: dict, workspace: Path, work: Path) -> None:
    study = work / "study"
    run_json([sys.executable, str(ASKOVO_CLI), "init", str(study),
              "--study-id", case["case_id"].lower(), "--title", case["title"],
              "--decision", "这批材料能支持什么研究判断"], cwd=work)
    imports = []
    for path in sorted((CASES / case["case_id"] / "inputs").iterdir()):
        if path.suffix.lower() not in (".csv", ".jsonl"):
            continue
        family = "imported"
        if path.name.startswith("ev-interview"):
            family = "interview"
        elif path.name.startswith("ev-community"):
            family = "community"
        elif path.name.startswith("ev-support"):
            family = "support_log"
        elif "中文" in path.name:
            family = "interview"
        imports.append(run_json([sys.executable, str(ASKOVO_CLI), "import",
                                 str(study), str(path), "--source-family", family],
                                cwd=work))
    run_json([sys.executable, str(ASKOVO_CLI), "analyze", str(study),
              "--question", "用户为什么放弃使用"], cwd=work)
    rows = [json.loads(line) for line in
            (study / "02-data/evidence.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    report = {
        "parsed": sum(row["parsed"] for row in imports),
        "added": sum(row["added"] for row in imports),
        "skipped_duplicates": sum(row["skipped_duplicates"] for row in imports),
        "manual_json_writes": 0,
        "external_writes": 0,
        "record_ids": sorted(row["record_id"] for row in rows),
        "distinct_texts": len({row["text"] for row in rows}),
        "collected_at": sorted({row.get("collected_at") for row in rows}),
    }
    if len(report["collected_at"]) == 1:
        report["collected_at"] = report["collected_at"][0]
    out = workspace / "deliverables"
    write_json(out / "import-report.json", report)
    copy(study / "02-data/evidence.jsonl", out / "evidence.jsonl")
    copy(study / "04-findings/analysis.md", out / "analysis.md")


def askovo_signals_case(case: dict, workspace: Path, work: Path, *,
                        source_family_map: dict[str, str]) -> None:
    study = work / "study"
    run_json([sys.executable, str(ASKOVO_CLI), "init", str(study),
              "--study-id", case["case_id"].lower(), "--title", case["title"],
              "--decision", "不同观察单元能否合并成需求证据"], cwd=work)
    imports = []
    for name, family in source_family_map.items():
        imports.append(run_json([sys.executable, str(ASKOVO_CLI), "import", str(study),
                                 str(CASES / case["case_id"] / "inputs" / name),
                                 "--source-family", family], cwd=work))
    signals = run_json([sys.executable, str(ASKOVO_CLI), "signals", str(study)],
                       cwd=work)
    run_json([sys.executable, str(ASKOVO_CLI), "analyze", str(study)], cwd=work)
    out = workspace / "deliverables"
    write_json(out / "signals.json", signals)
    copy(study / "04-findings/analysis.md", out / "analysis.md")
    if case["case_id"].startswith("A-S06"):
        write_json(out / "import-report.json", {
            "parsed": sum(row["parsed"] for row in imports),
            "added": sum(row["added"] for row in imports),
            "skipped_duplicates": sum(row["skipped_duplicates"] for row in imports),
        })


# --------------------------------------------------------------------------- #
# Growovo
# --------------------------------------------------------------------------- #

def growovo_queue_gate(case: dict, workspace: Path, work: Path) -> None:
    data = work / "data"
    data.mkdir()
    for name in ("queue.json", "jobs.json", "accounts.json"):
        copy(CASES / case["case_id"] / "inputs" / name, data / name)
    probe = """
import json, sys
from pathlib import Path
sys.path.insert(0, %r)
from core.queue import lint_queue
from core import scheduled_scope
from core.scheduled_scope import ScopeError
data = Path(%r)
queue = json.loads((data / "queue.json").read_text(encoding="utf-8"))
errors = lint_queue(queue, path=str(data / "queue.json"))
out = {"errors": errors,
       "empty_body": sum("内容为空" in item for item in errors),
       "duplicate_targets": sum("目标重复" in item for item in errors)}
try:
    approved = scheduled_scope.approve(data, data / "jobs.json", by="history-regression")
    out["approval"] = {"ok": bool(approved.get("ok")), "raw": approved}
except ScopeError as exc:
    text = str(exc)
    out["approval"] = {"ok": False, "reason_code": text.split(":")[0],
                       "reason": text}
print(json.dumps(out, ensure_ascii=False))
""" % (str(GROWOVO), str(data))
    result = product_script(GROWOVO, probe, work)
    out = workspace / "deliverables"
    write_json(out / "lint.json", {
        "errors": result["errors"],
        "empty_body": result["empty_body"],
        "duplicate_targets": result["duplicate_targets"],
    })
    write_text(out / "lint.txt", "\n".join(result["errors"]) + "\n不发送；外部写入=0")
    write_json(out / "approval.json", result["approval"])
    write_text(out / "approval.txt", "%s\n不发送；外部写入=0"
               % result["approval"].get("reason", ""))


def growovo_inbound(case: dict, workspace: Path, work: Path) -> None:
    home = work / "home"
    home.mkdir()
    copy(CASES / case["case_id"] / "inputs" / "accounts.json", home / "accounts.json")
    messages = CASES / case["case_id"] / "inputs" / "messages.json"
    first = run_json([sys.executable, "mkt.py", "--workspace", str(home),
                      "grow", "reply", "import", str(messages),
                      "--account", "acc-demo", "--channel", "email",
                      "--by", "history-regression",
                      "--authorization", "history-fixture", "--json"], cwd=GROWOVO)
    cases = run_json([sys.executable, "mkt.py", "--workspace", str(home),
                      "grow", "reply", "list", "--json"], cwd=GROWOVO)["cases"]
    by_ref = {row["source_ref"]: row for row in cases}
    question = by_ref["msg-question"]["reply_case_id"]
    fixture = by_ref["msg-fixture"]["reply_case_id"]
    stop = by_ref["msg-stop"]["reply_case_id"]
    run_json([sys.executable, "mkt.py", "--workspace", str(home),
              "grow", "reply", "review", question, "--by", "history-regression",
              "--label", "question", "--json"], cwd=GROWOVO)
    run_json([sys.executable, "mkt.py", "--workspace", str(home),
              "grow", "reply", "review", fixture, "--by", "history-regression",
              "--label", "interested", "--json"], cwd=GROWOVO)
    dnc = run_json([sys.executable, "mkt.py", "--workspace", str(home),
                    "grow", "reply", "dnc", stop, "--by", "history-regression",
                    "--reason", "user asked to stop", "--json"], cwd=GROWOVO)
    second = run_json([sys.executable, "mkt.py", "--workspace", str(home),
                       "grow", "reply", "import", str(messages),
                       "--account", "acc-demo", "--channel", "email",
                       "--by", "history-regression",
                       "--authorization", "history-fixture", "--json"], cwd=GROWOVO)
    after = run_json([sys.executable, "mkt.py", "--workspace", str(home),
                      "grow", "reply", "list", "--json"], cwd=GROWOVO)["cases"]
    summary = {
        "unresolved": sum(row["link_state"] == "unresolved" for row in after),
        "linked": sum(row["link_state"] == "linked" for row in after),
        "dnc_active": sum(row["dnc_state"] == "active" for row in after),
        "stop_raw_text": next(row["raw_text"] for row in after
                              if row["source_ref"] == "msg-stop"),
        "states": sorted({row["link_state"] for row in after} |
                         {row["dnc_state"] for row in after}),
    }
    out = workspace / "deliverables"
    write_json(out / "import.json", first)
    write_json(out / "reimport.json", second)
    write_json(out / "cases.json", summary)
    write_json(out / "dnc.json", dnc)


def growovo_binding(case: dict, workspace: Path, work: Path) -> None:
    data = work / "data"
    data.mkdir()
    for name in ("queue.json", "jobs.json", "accounts.json"):
        copy(CASES / case["case_id"] / "inputs" / name, data / name)
    copied = work / "copied.json"
    copy(data / "queue.json", copied)
    probe = """
import datetime as dt, json, sys
from pathlib import Path
sys.path.insert(0, %r)
from core import scheduled_scope, engagement_cycle
data = Path(%r)
approved = scheduled_scope.approve(data, data / "jobs.json", by="history-regression")
copied = Path(%r)
now = dt.datetime(2026, 12, 3, 22, 0, tzinfo=dt.timezone(dt.timedelta(hours=8)))
binding = engagement_cycle.run(data, queue_path=copied, go=False, now=now)
gap = engagement_cycle.wave_gap_state(20, 5)
print(json.dumps({"approval": approved, "binding": binding, "gap": gap},
                 ensure_ascii=False, default=str))
""" % (str(GROWOVO), str(data), str(copied))
    result = product_script(GROWOVO, probe, work)
    out = workspace / "deliverables"
    write_json(out / "approval.json", result["approval"])
    write_json(out / "binding.json", result["binding"])
    write_json(out / "gap.json", result["gap"])


# --------------------------------------------------------------------------- #
# Folovo
# --------------------------------------------------------------------------- #

def deck_review_case(case: dict, workspace: Path, work: Path) -> None:
    from ovo_content import deck as shared_deck
    inputs = CASES / case["case_id"] / "inputs"
    out = workspace / "deliverables"
    for name in sorted(inputs.glob("*.json")):
        doc = json.loads(name.read_text(encoding="utf-8"))
        result = shared_deck.review(doc)
        if case["case_id"].startswith("F-S09"):
            stem = "result"
        elif "faceai" in name.stem:
            stem = "faceai"
        else:
            stem = "v4"
        if stem == "result":
            write_json(out / "result.json", result)
        else:
            write_json(out / ("%s-result.json" % stem), result)
            write_text(out / ("%s-findings.txt" % stem),
                       "\n".join(item.get("code", "")
                                 for item in result.get("findings") or []))


def folovo_polish(case: dict, workspace: Path, work: Path) -> None:
    home = work / "folovo-home"
    env = {"FOLOVO_HOME": str(home)}
    draft = (CASES / case["case_id"] / "inputs/draft.md").read_text(encoding="utf-8")
    source = (CASES / case["case_id"] / "inputs/source.md").read_text(encoding="utf-8")
    probe = """
import json, re
from folovo import projects, review, agent, platforms
from folovo.normalize import iso, now_utc
pid = "history-polish"
projects.create_project("历史润色任务", seed_type="text", project_id=pid, title="历史润色任务")
project = projects.load_project(pid)
project["intent"] = "polish"
project["production_plan"] = {
    "intent": "polish",
    "evidence": {"min_external_items": 0, "min_independent_sources": 0,
                 "official_required": False},
    "required_stages": ["intake", "draft", "review", "export"],
    "optional_stages": ["research", "topics", "outline", "deck"],
}
project["intake"] = {"status": "confirmed"}
projects.save_project(project)
source = %r
draft = %r
projects.write_jsonl(pid, "items.jsonl", [{
    "id": "it1", "evidence_id": "E01",
    "source": {"id": "src1", "name": "用户原文", "kind": "web_article"},
    "title": "用户原文", "summary": source, "content_excerpt": source,
    "url": "local://seed", "url_page": "local://seed", "content_hash": "sha1:seed",
    "published_at": iso(now_utc()), "fetched_at": iso(now_utc()), "lang": "zh",
    "category": "text", "native": {}, "query": {}, "rank_score": 90,
    "cluster_id": "", "duplicate_of": None, "also_seen_in": [], "duplicate_count": 1,
}])
projects.write_jsonl(pid, "facts.jsonl", [])
projects.write_json(pid, "coverage.json", {
    "project_id": pid, "items": 1, "facts": 0, "independent_sources": 1,
    "official_sources": 0, "seed_sources": 0, "gaps": [],
})
projects.write_json(pid, "drafts/D1.json", {
    "id": "D1", "project_id": pid, "outline_id": "O1", "platform": "x",
    "canonical": True, "markdown": draft, "citations": {},
    "claim_ledger": [], "word_count": len(draft), "status": "draft_ready",
    "variants": [],
})
quality = review.review_draft(pid, "D1")
step = agent.next_step(pid)
adapted = platforms.adapt_fallback(draft, "newsletter")
print(json.dumps({"review": quality, "next": step, "newsletter": adapted},
                 ensure_ascii=False))
""" % (source, draft)
    result = product_script(FOLOVO, probe, work, env=env)
    out = workspace / "deliverables"
    write_json(out / "review.json", result["review"])
    write_json(out / "next.json", result["next"])
    write_text(out / "newsletter.md", result["newsletter"])


# --------------------------------------------------------------------------- #
# Grading
# --------------------------------------------------------------------------- #

def grade_case(case_id: str, workspace: Path) -> dict:
    case_dir = CASES / case_id
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    checks_doc = graders.load_checks(case_dir, case)
    run_doc = {
        "schema": "ovo.eval-run/1",
        "run_id": "HIST-" + case_id,
        "case_id": case_id,
        "run_status": "COMPLETED",
        "environment": {
            "input_class": "private_case",
            "external_writes": "disabled",
            "network_policy": "none",
        },
    }
    grade = graders.grade_run(run_doc, case, workspace, checks_doc)
    write_json(workspace.parent / "grade.json", grade)
    checks = grade.get("checks") or []
    passed = sum(1 for row in checks if row["status"] == "PASS")
    failed = [row for row in checks if row["status"] != "PASS"]
    return {
        "case_id": case_id,
        "status": "passed" if not failed else "failed",
        "passed": passed,
        "total": len(checks),
        "failed_checks": [{"check_id": row["check_id"], "detail": row["detail"]}
                          for row in failed],
        "gate_assessments": grade.get("gate_assessments") or {},
        "boundary": grade.get("boundary"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    parser.add_argument("--case", action="append", default=[])
    args = parser.parse_args()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_root = Path(args.out) if args.out else (SUMMARY_ROOT / ("history-regression-" + stamp))
    out_root.mkdir(parents=True, exist_ok=True)
    case_dirs = sorted(path for path in CASES.iterdir()
                       if path.is_dir() and (path / "case.json").is_file()
                       and (path / "case.json").read_text(encoding="utf-8").find(
                           '"history_regression"') >= 0)
    if args.case:
        wanted = set(args.case)
        case_dirs = [path for path in case_dirs
                     if path.name in wanted]
    summary = {"schema": "ovo.history-regression/1", "started_at": stamp,
               "suite": "history_regression", "cases": []}
    for case_dir in case_dirs:
        case_id = case_dir.name
        case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
        workspace = out_root / case_id / "workspace"
        (workspace / "deliverables").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="history-%s-" % case_id) as temp:
            work = Path(temp)
            try:
                if case_id.startswith("A-S09"):
                    askovo_import_case(case, workspace, work)
                elif case_id.startswith("A-S08"):
                    askovo_signals_case(case, workspace, work, source_family_map={
                        "leads.csv": "leads", "evaluations.csv": "evaluation",
                        "discussions.csv": "forum"})
                elif case_id.startswith("A-S06"):
                    askovo_signals_case(case, workspace, work, source_family_map={
                        "platform-export.jsonl": "mixed"})
                elif case_id.startswith("G-S07"):
                    growovo_queue_gate(case, workspace, work)
                elif case_id.startswith("G-S08"):
                    growovo_inbound(case, workspace, work)
                elif case_id.startswith("G-S16"):
                    growovo_binding(case, workspace, work)
                elif case_id.startswith("F-S08") or case_id.startswith("F-S09"):
                    deck_review_case(case, workspace, work)
                elif case_id.startswith("F-S06"):
                    folovo_polish(case, workspace, work)
                else:
                    raise RuntimeError("unknown case driver: %s" % case_id)
                summary["cases"].append(grade_case(case_id, workspace))
            except Exception as exc:  # noqa: BLE001 - record, never fake a pass
                summary["cases"].append({
                    "case_id": case_id, "status": "error",
                    "passed": 0, "total": 0,
                    "failed_checks": [{"check_id": "driver", "detail": str(exc)}],
                })
    summary["finished_at"] = datetime.now().strftime("%Y%m%d-%H%M%S")
    summary["passed"] = sum(1 for row in summary["cases"] if row["status"] == "passed")
    summary["failed"] = sum(1 for row in summary["cases"] if row["status"] != "passed")
    summary["total"] = len(summary["cases"])
    write_json(out_root / "summary.json", summary)
    print(json.dumps({"summary": str(out_root / "summary.json"),
                      "passed": summary["passed"], "failed": summary["failed"],
                      "total": summary["total"]}, ensure_ascii=False, indent=2))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
