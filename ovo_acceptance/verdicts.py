"""The family verdict words, declared once.

There are two layers, and they are deliberately not the same set:

``CANONICAL`` — the seven aggregate verdicts listed in
``contracts/family-vocabulary.json``. Use these when judging a delivered
result: an acceptance bundle, a content review, a policy lint, a preflight run.

``CHECK_LEVEL`` — the five words a single inspection may return.
``UNCHECKED`` (not inspected) and ``INDETERMINATE`` (inspected but
undecidable) exist so that "we did not measure this" never reads as "it
passed"; they are translated into the canonical table by
``CHECK_TO_CANONICAL``, which must stay equal to ``verdicts.sources.proof`` in
the contract file.

``aggregate()`` is the only place that turns finding counts into a verdict, so
two reviewers looking at the same input cannot answer with different words.
Before this module the same situation produced ``PASS_WITH_WARNING`` in
``ovo_content``, ``PASS_WITH_WARNINGS`` in preflight and Growovo's policy lint,
and plain ``PASS`` in the deck review — three spellings and one missing pass.
"""
from __future__ import annotations

from typing import Optional

#: The seven family verdicts. Aggregate judgements only.
CANONICAL = ("PASS", "PASS_WITH_GAP", "FAIL", "BLOCKED",
             "UNPROVEN", "EXPIRED", "NOT_APPLICABLE")

#: What one inspection returns. A check can also answer "I was not run".
CHECK_LEVEL = ("PASS", "FAIL", "UNCHECKED", "INDETERMINATE", "EXPIRED")

#: Mirrors ``verdicts.sources.proof``; ``tests/test_verdict_vocabulary.py``
#: fails when the two drift apart.
CHECK_TO_CANONICAL = {
    "PASS": "PASS",
    "FAIL": "FAIL",
    "UNCHECKED": "UNPROVEN",
    "INDETERMINATE": "UNPROVEN",
    "EXPIRED": "EXPIRED",
}

#: Verdicts a consumer may treat as "usable". A gap is not a failure.
PASSING = ("PASS", "PASS_WITH_GAP")


def aggregate(errors: int = 0, unchecked: int = 0, warnings: int = 0) -> str:
    """Turn finding counts into one verdict.

    ``unchecked`` outranks ``warnings``: something not measured is a bigger gap
    than something measured with a remark. With ``unchecked`` the result stays
    on the check level (``UNCHECKED``) on purpose — call :func:`to_canonical`
    when the answer has to sit in the family table.
    """
    if errors:
        return "FAIL"
    if unchecked:
        return "UNCHECKED"
    if warnings:
        return "PASS_WITH_GAP"
    return "PASS"


def is_pass(verdict: Optional[str]) -> bool:
    return verdict in PASSING


def to_canonical(verdict: str) -> str:
    return CHECK_TO_CANONICAL.get(verdict, verdict)


__all__ = [
    "CANONICAL", "CHECK_LEVEL", "CHECK_TO_CANONICAL", "PASSING",
    "aggregate", "is_pass", "to_canonical",
]
