"""能力接线率的只读报告：把使用记录折成区间，不折成一句「基本都正常」。

为什么需要这一层
----------------
四个产品都会在共享层不可用时回退到本地实现，并把回退写进
``ovo.capability-usage/1`` 记录（见 :mod:`ovo_acceptance.capability_usage`）。
只有计数时，最常见的读法是「失败 2 条、成功 38 条，成功率 95%」——把
38/40 当成一个确定的数字。样本这么小，点估计撑不住这个语气。

这里用 :mod:`ovo_acceptance.experiment_stats` 的 Wilson 区间给成功率一个
描述性范围，并明确：区间是描述性的，不是 p 值、不是因果，样本不足时不下
结论。它读的是使用记录，**不是业务结果**：能力接上不等于交付成功。

边界
----
- 只做汇总，不改任何产品的运行；没有记录就是「还没测」，不是「没问题」。
- 不把两个产品的成功率放一起做两臂检验：它们不是随机分组，人群不同。
  真要做两臂比较，得先有 ``experiment_stats.two_arm`` 要求的那种分组记录，
  这里不造。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from . import experiment_stats

SCHEMA = "ovo.capability-usage-report/1"
BOUNDARY = ("成功率是描述性区间，不是 p 值、因果结论或上线依据；"
            "样本不足时保持「还不能下结论」")
#: 与 experiment_stats 同一门槛：一条能力至少 30 次调用，区间才值得读。
MIN_SAMPLE = experiment_stats.MIN_PER_ARM


def _rows(paths: Iterable[Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in paths:
        path = Path(item)
        if path.is_dir():
            candidates = sorted(path.glob("*.jsonl"))
        else:
            candidates = [path]
        for candidate in candidates:
            if not candidate.is_file():
                continue
            for line in candidate.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    row.setdefault("_source", str(candidate))
                    rows.append(row)
    return rows


def _band(successes: int, total: int) -> Dict[str, Any]:
    """单臂成功率的描述性区间；样本不足时把话说明白。"""
    if total <= 0:
        return {"available": False, "reason": "没有记录：这不是「没问题」，是还没测"}
    interval = experiment_stats.wilson(successes, total)
    low, high = interval["low"], interval["high"]
    return {
        "available": True,
        "successes": successes,
        "total": total,
        "rate": round(successes / total, 4),
        "low": low,
        "high": high,
        "min_sample": MIN_SAMPLE,
        "sample_sufficient": total >= MIN_SAMPLE,
        "wording": (f"{successes}/{total} 接上了共享层（{successes / total:.0%}），"
                    f"95% Wilson 区间 {low:.0%}–{high:.0%}；"
                    + ("样本量够读区间，但仍只是描述" if total >= MIN_SAMPLE
                       else f"样本 {total} < {MIN_SAMPLE}，区间很宽，不要据此下结论")),
    }


def report(paths: Iterable[Any]) -> Dict[str, Any]:
    """按能力汇总：次数、状态分布、成功率区间、最近的回落原因。"""
    rows = _rows(paths)
    by_capability: Dict[str, Dict[str, Any]] = {}
    by_product: Dict[str, int] = {}
    for row in rows:
        capability = str(row.get("capability") or "unknown")
        entry = by_capability.setdefault(capability, {
            "capability": capability, "total": 0, "by_status": {}, "fallbacks": [],
            "products": {},
        })
        entry["total"] += 1
        status = str(row.get("status") or "unknown")
        entry["by_status"][status] = entry["by_status"].get(status, 0) + 1
        product = str(row.get("product") or "unknown")
        entry["products"][product] = entry["products"].get(product, 0) + 1
        by_product[product] = by_product.get(product, 0) + 1
        fallback = str(row.get("fallback") or "")
        if fallback and fallback not in [item["reason"] for item in entry["fallbacks"]]:
            entry["fallbacks"].append({"reason": fallback, "at": row.get("at", ""),
                                       "product": product})
    capabilities = []
    for entry in sorted(by_capability.values(), key=lambda item: item["capability"]):
        statuses = entry["by_status"]
        successes = int(statuses.get("ok") or 0)
        entry["band"] = _band(successes, entry["total"])
        entry["fallbacks"] = entry["fallbacks"][-3:]
        capabilities.append(entry)
    return {
        "schema": SCHEMA,
        "sources": [str(item) for item in (paths if isinstance(paths, (list, tuple)) else [paths])],
        "total": len(rows),
        "by_product": by_product,
        "capabilities": capabilities,
        "not_measured": len(rows) == 0,
        "two_arm_unavailable": ("没有随机分组记录：跨产品成功率不做两臂检验，"
                                "experiment_stats.two_arm 需要真正的分组样本"),
        "boundary": BOUNDARY,
    }


def main(argv: List[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="ovo-acceptance usage",
        description="共享能力接线率：读 ovo.capability-usage/1 记录，给出成功率区间")
    parser.add_argument("paths", nargs="+", help="JSONL 记录文件或目录（读目录下所有 *.jsonl）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    body = report(args.paths)
    if args.json:
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return 0
    if body["not_measured"]:
        print("没有读到任何使用记录：这不是「没问题」，是还没测。")
        print(f"边界：{body['boundary']}")
        return 0
    print(f"共 {body['total']} 条记录；产品分布："
          + "，".join(f"{name} {count}" for name, count in sorted(body["by_product"].items())))
    for entry in body["capabilities"]:
        band = entry["band"]
        print(f"\n## {entry['capability']}（{entry['total']} 次）")
        if band.get("available"):
            print(f"- {band['wording']}")
        else:
            print(f"- {band.get('reason')}")
        for item in entry["fallbacks"]:
            print(f"- 回落：{item['reason']}（{item['product']} @ {item['at']}）")
    print(f"\n注意：{body['two_arm_unavailable']}")
    print(f"边界：{body['boundary']}")
    return 0
