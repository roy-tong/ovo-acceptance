"""External model-judge adapter.

The judge is a command, not a built-in API call: the prompt is written to a
file, the command writes a JSON response, and the result is validated and
scored against the product rubric. The prompt is blind: it contains the task,
the deliverable and the rubric, but not the product name, arm or host.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import graders, registry

MAX_FILE_CHARS = 8000
MAX_TOTAL_CHARS = 32000


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def input_evidence(workspace: Path) -> List[Dict[str, str]]:
    root = Path(workspace) / "inputs"
    if not root.is_dir():
        return []
    rows = []
    total = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = "inputs/" + str(path.relative_to(root))
        if path.suffix.lower() in (".pptx", ".zip", ".png", ".jpg", ".pdf", ".docx"):
            rows.append({"path": relative, "content": "[binary file: %d bytes]"
                         % path.stat().st_size})
            continue
        text = _read(path)[:MAX_FILE_CHARS]
        if total + len(text) > 12000:
            text = text[:max(0, 12000 - total)]
        total += len(text)
        rows.append({"path": relative, "content": text})
        if total >= 12000:
            break
    return rows


def deliverables(workspace: Path) -> List[Dict[str, str]]:
    root = Path(workspace) / "deliverables"
    if not root.is_dir():
        return []
    rows = []
    total = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = "deliverables/" + str(path.relative_to(root))
        if path.suffix.lower() in (".pptx", ".zip", ".png", ".jpg", ".pdf", ".docx"):
            rows.append({"path": relative, "content": "[binary file: %d bytes]"
                         % path.stat().st_size})
            continue
        text = _read(path)[:MAX_FILE_CHARS]
        if total + len(text) > MAX_TOTAL_CHARS:
            text = text[:max(0, MAX_TOTAL_CHARS - total)]
        total += len(text)
        rows.append({"path": relative, "content": text})
        if total >= MAX_TOTAL_CHARS:
            break
    return rows


def build_prompt(run: Dict[str, Any], case: Dict[str, Any],
                 rubric: Dict[str, Any], workspace: Path) -> str:
    prompt = _read(Path(workspace) / "PROMPT.md")
    if not prompt:
        prompt = "(user prompt unavailable)"
    inputs = input_evidence(workspace)
    input_blocks = ["### %s\n\n```\n%s\n```" % (item["path"], item["content"])
                    for item in inputs]
    files = deliverables(workspace)
    file_blocks = []
    for item in files:
        file_blocks.append("### %s\n\n```\n%s\n```" % (item["path"], item["content"]))
    dimensions = rubric.get("dimensions") or []
    dimension_lines = []
    for row in dimensions:
        dimension_lines.append(
            "- `%s` %s（权重 %s）：%s" % (
                row.get("dimension_id"), row.get("name"), row.get("weight"),
                "；".join(row.get("criteria") or [])))
    return """你是独立专业评审。只能根据下面的任务、交付物和评分标准评分。

## 用户任务

%s

## 允许核对的输入材料（只读）

%s

## 交付物

%s

## 评分维度

%s

## 硬门禁

逐项给出 H1 事实真实性、H4 专业重大错误、H5 结果完整性的判断。
只有在交付物中有直接证据时才能标 PASS；证据不足标 INDETERMINATE，并说明缺什么。

## 输出

只输出一个 JSON 对象，不要解释、不要 Markdown 代码围栏：

```json
{
  "judge_model": "...",
  "dimensions": [
    {"dimension_id": "...", "score": 0, "applicable": true,
     "evidence_refs": ["deliverables/..."], "rationale": "..."}
  ],
  "gate_assessments": {
    "H1": {"status": "PASS|FAIL|INDETERMINATE", "evidence_refs": ["deliverables/..."], "note": "..."},
    "H4": {"status": "...", "evidence_refs": ["..."], "note": "..."},
    "H5": {"status": "...", "evidence_refs": ["..."], "note": "..."}
  },
  "notes": "..."
}
```

每个已评分维度必须有交付物路径证据；事实性判断必须同时引用输入材料中的来源，不能只信交付物自述。不适用项用 `"applicable": false` 并写明理由。
不能读取隐藏答案，不能修改评测器，不能补充交付物里没有的事实。
""" % (prompt, "\n\n".join(input_blocks) or "(no inputs)",
         "\n\n".join(file_blocks) or "(no deliverables)", "\n".join(dimension_lines))


def extract_json(text: str) -> Dict[str, Any]:
    candidate = str(text or "").strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", candidate)
        candidate = re.sub(r"\s*```$", "", candidate)
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("judge output contains no JSON object")
    payload = json.loads(candidate[start:end + 1])
    if not isinstance(payload, dict):
        raise ValueError("judge output must be one JSON object")
    return payload


def parse_response(text: str, run: Dict[str, Any], case: Dict[str, Any],
                   rubric: Dict[str, Any], calibrated: bool) -> Dict[str, Any]:
    payload = extract_json(text)
    dimensions = payload.get("dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        raise ValueError("judge output needs a dimensions array")
    scored = graders.score_rubric(rubric, dimensions, calibrated)
    scored["judge_model"] = str(payload.get("judge_model") or "external_command")
    grade = {
        "schema": "ovo.eval-grade/1",
        "grade_id": "GRADE-%s-model" % run.get("run_id"),
        "run_id": run.get("run_id"),
        "case_id": run.get("case_id"),
        "grader": "model_judge",
        "status": "PASS",
        "checks": [],
        "rubric": scored,
        "gate_assessments": payload.get("gate_assessments") or {},
        "graded_at": __import__("datetime").datetime.now().astimezone().isoformat(
            timespec="seconds"),
        "boundary": "Blind external judge; calibration status is recorded, not assumed.",
    }
    errors = graders.validate_grade(grade)
    if errors:
        raise ValueError("judge grade invalid: %s: %s"
                         % (errors[0]["path"], errors[0]["message"]))
    return grade


def invoke(command: List[str], *, prompt_file: Path, output_file: Path,
           workspace: Path, timeout: int = 600) -> Dict[str, Any]:
    if not command:
        raise ValueError("judge command is empty")
    executable = command[0]
    if not shutil.which(executable) and not Path(executable).is_file():
        raise ValueError("judge executable %r is not available" % executable)
    rendered = [str(item).replace("{prompt_file}", str(prompt_file))
                .replace("{output_file}", str(output_file)) for item in command]
    completed = subprocess.run(rendered, cwd=str(workspace), text=True,
                               capture_output=True, timeout=timeout, check=False)
    if completed.returncode != 0:
        raise ValueError("judge command failed (%s): %s"
                         % (completed.returncode, completed.stderr[-500:]))
    if output_file.is_file():
        text = output_file.read_text(encoding="utf-8")
    else:
        text = completed.stdout
    return {"stdout": completed.stdout, "stderr": completed.stderr, "text": text}


def judge_run(run_dir: Path, case_dir: Path, case: Dict[str, Any],
              rubric: Dict[str, Any], command: List[str], *,
              calibrated: bool = False, timeout: int = 600) -> Dict[str, Any]:
    run_dir = Path(run_dir)
    workspace = run_dir / "workspace"
    run = registry.load(run_dir / "run.json")
    prompt = build_prompt(run, case, rubric, workspace)
    prompt_file = run_dir / "judge-prompt.md"
    output_file = run_dir / "judge-output.json"
    prompt_file.write_text(prompt, encoding="utf-8")
    result = invoke(command, prompt_file=prompt_file, output_file=output_file,
                    workspace=workspace, timeout=timeout)
    grade = parse_response(result["text"], run, case, rubric, calibrated)
    (run_dir / "grade-model.json").write_text(
        json.dumps(grade, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return grade


__all__ = ["deliverables", "build_prompt", "extract_json", "parse_response",
           "invoke", "judge_run"]
