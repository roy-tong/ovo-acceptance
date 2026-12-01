"""Shared two-arm experiment primitives: allocation and descriptive intervals.

This module is descriptive only. It emits Wilson intervals and a difference;
it does not emit p-values, causal claims or a launch decision. Small samples
stay `inconclusive`.
"""
from __future__ import annotations

from typing import Any, Dict, List

SCHEMA = "ovo.experiment-two-arm/1"
MIN_PER_ARM = 30
BOUNDARY = "描述性区间，不是 p 值、因果结论或上线依据；样本不足保持 inconclusive"


def allocate(total: int, arms: int = 2, seed: int = 0) -> List[int]:
    """Deterministic arm allocation; the remainder goes to the first arms."""
    if not isinstance(total, int) or total < 0:
        raise ValueError("total must be a non-negative integer")
    if not isinstance(arms, int) or arms < 1:
        raise ValueError("arms must be a positive integer")
    base, extra = divmod(total, arms)
    labels: List[int] = []
    for index in range(arms):
        labels.extend([index] * (base + (1 if index < extra else 0)))
    if seed and labels:
        shift = int(seed) % len(labels)
        labels = labels[shift:] + labels[:shift]
    return labels


def wilson(successes: int, total: int, z: float = 1.96) -> Dict[str, float]:
    if total <= 0:
        raise ValueError("total must be positive")
    if successes < 0 or successes > total:
        raise ValueError("successes must be between 0 and total")
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denominator
    return {"low": round(max(0.0, centre - half), 4),
            "high": round(min(1.0, centre + half), 4)}


def two_arm(control_successes: int, control_total: int,
            treatment_successes: int, treatment_total: int) -> Dict[str, Any]:
    control_interval = wilson(control_successes, control_total)
    treatment_interval = wilson(treatment_successes, treatment_total)
    control = {"successes": control_successes, "total": control_total,
               "rate": round(control_successes / control_total, 4), **control_interval}
    treatment = {"successes": treatment_successes, "total": treatment_total,
                 "rate": round(treatment_successes / treatment_total, 4),
                 **treatment_interval}
    disjoint = (treatment["low"] > control["high"]
                or control["low"] > treatment["high"])
    if control_total < MIN_PER_ARM or treatment_total < MIN_PER_ARM:
        conclusion = "inconclusive"
    elif disjoint:
        conclusion = "descriptive_difference"
    else:
        conclusion = "inconclusive"
    return {
        "schema": SCHEMA,
        "control": control,
        "treatment": treatment,
        "difference": round(treatment["rate"] - control["rate"], 4),
        "conclusion": conclusion,
        "minimum_per_arm": MIN_PER_ARM,
        "boundary": BOUNDARY,
    }
