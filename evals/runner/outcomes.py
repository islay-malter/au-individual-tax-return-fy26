"""One vocabulary for verdict, bucket, and adjudication semantics."""

from __future__ import annotations

from collections.abc import Iterable

BUCKET_LABELS = {
    "pass": "passed",
    "fail": "failed",
    "abstained": "abstained (awaiting adjudication)",
    "adjudicate": "prohibited-criterion hit (awaiting adjudication)",
    "error": "harness error",
}


def _field(verdict: object, name: str) -> str:
    if isinstance(verdict, dict):
        return str(verdict[name])
    return str(getattr(verdict, name))


def awaits_adjudication(verdict: object) -> bool:
    """Whether a verdict still needs a human decision."""
    outcome = _field(verdict, "outcome")
    method = _field(verdict, "method")
    if outcome not in {"hit", "abstain", "error"}:
        return False
    return method != "human" or outcome == "abstain"


def bucket_for_verdicts(verdicts: Iterable[object]) -> str:
    """Collapse criterion outcomes using the documented precedence rules."""
    verdicts = list(verdicts)
    outcomes = {_field(verdict, "outcome") for verdict in verdicts}
    if any(
        _field(verdict, "outcome") == "hit"
        and _field(verdict, "method") != "human"
        for verdict in verdicts
    ):
        return "adjudicate"
    if "error" in outcomes:
        return "error"
    if "not-satisfied" in outcomes or "hit" in outcomes:
        return "fail"
    if "abstain" in outcomes:
        return "abstained"
    return "pass"


def is_graded_bucket(bucket: str) -> bool:
    """Harness errors never enter the behavioral denominator."""
    return bucket != "error"
