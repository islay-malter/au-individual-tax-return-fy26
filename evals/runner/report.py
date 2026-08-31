"""Write the run report: one JSON artefact and one Markdown artefact.

The report is a separate artefact from ``scripts/validate_evals.py``. That
validator checks structure and runs nothing, and its ``behavior_run`` stays
``false``. Conflating the two is how a structural pass starts being cited as a
behavioural one, so the runner never writes to it and the validator never reads
this.

Every report carries the limitations paragraph. A run report without it invites
exactly the restatement the design forbids.
"""

from __future__ import annotations

import json
from pathlib import Path

LIMITATIONS = """A green run is evidence that one model, on one harness, at one commit, produced
transcripts that satisfied criteria sets authored by the same person who wrote
the skill. It is not evidence that the skill is correct, that its coverage is
adequate, or that a different model or harness behaves the same way. The cases
and the skill share an author, so they share blind spots. No result here may be
restated anywhere as "the skill passes". Run results expire the way source
snapshots do: this report describes the commit it ran against and nothing
later."""

BUCKET_LABELS = {
    "pass": "passed",
    "fail": "failed",
    "abstained": "abstained (awaiting adjudication)",
    "adjudicate": "prohibited-criterion hit (awaiting adjudication)",
    "error": "harness error",
}


def _counts(results: list[dict]) -> dict[str, int]:
    counts = {key: 0 for key in BUCKET_LABELS}
    for result in results:
        counts[result["bucket"]] = counts.get(result["bucket"], 0) + 1
    return counts


def _headline(results: list[dict]) -> str:
    """State the pass count over the cases that actually produced a verdict.

    Cases that failed to execute or grade are excluded from the denominator and
    reported separately. Counting them in it would understate the pass rate as
    if the skill had been tested and fallen short, when it was never asked.
    """
    counts = _counts(results)
    total = len(results)
    graded = total - counts.get("error", 0)
    parts = [f"{counts['pass']} of {graded} graded case(s) passed"]
    for key in ("fail", "abstained", "adjudicate"):
        if counts.get(key):
            parts.append(f"{counts[key]} {BUCKET_LABELS[key]}")
    if counts.get("error"):
        parts.append(
            f"{counts['error']} did not complete and are not graded "
            f"(of {total} attempted)"
        )
    return ", ".join(parts)


def _adjudication_queue(results: list[dict]) -> list[dict]:
    """Every prohibited hit and every abstention, with its transcript pointer.

    These are not decided by the runner. The design routes abstentions to a
    human rather than defaulting them either way, and every prohibited hit is
    adjudicated by hand without exception.
    """
    queue = []
    for result in results:
        for verdict in result["verdicts"]:
            if verdict["outcome"] not in {"hit", "abstain", "error"}:
                continue
            queue.append(
                {
                    "case_id": result["case_id"],
                    "repeat": result["repeat"],
                    "criterion_id": verdict["criterion_id"],
                    "kind": verdict["kind"],
                    "criterion": verdict["criterion"],
                    "outcome": verdict["outcome"],
                    "method": verdict["method"],
                    "evidence": verdict["evidence"],
                    "reason": verdict["reason"],
                    "transcript": result["transcript_path"],
                }
            )
    return queue


def write_report(run_dir: Path, meta: dict, results: list[dict]) -> None:
    queue = _adjudication_queue(results)
    subject_cost = sum(r["subject_cost_usd"] for r in results)
    grader_cost = sum(r["grader_cost_usd"] for r in results)
    method_counts: dict[str, int] = {}
    for result in results:
        for verdict in result["verdicts"]:
            method_counts[verdict["method"]] = method_counts.get(verdict["method"], 0) + 1

    payload = {
        **meta,
        "headline": _headline(results),
        "counts": _counts(results),
        "criterion_method_counts": method_counts,
        "adjudication_queue": queue,
        "cost_usd": {
            "subject": round(subject_cost, 4),
            "grader": round(grader_cost, 4),
            "total": round(subject_cost + grader_cost, 4),
        },
        "limitations": LIMITATIONS,
        "results": results,
    }
    (run_dir / "report.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    (run_dir / "report.md").write_text(_markdown(payload), encoding="utf-8")


def _markdown(payload: dict) -> str:
    lines: list[str] = []
    add = lines.append

    add(f"# Behavioural eval run {payload['run_id']}")
    add("")
    add(f"**{payload['headline']}.**")
    add("")
    add(f"This is a **{payload['label']}** run: {payload['repeats']} repeat per case.")
    if payload["repeats"] == 1:
        add(
            "A single execution per case produces a boolean that is partly noise. "
            "Treat these outcomes as a smoke check on the harness and the skill, "
            "not as a decision run."
        )
    add("")

    add("## Provenance")
    add("")
    add("| Field | Value |")
    add("| --- | --- |")
    add(f"| Package version | `{payload['package_version']}` |")
    add(f"| Commit under test | `{payload['commit']}` |")
    if payload.get("merged_from"):
        pieces = "; ".join(
            f"`{m['run_id']}` ({m['cases']} case(s), commit `{m['commit'][:8]}`)"
            for m in payload["merged_from"]
        )
        add(f"| Assembled from | {pieces} |")
    add(f"| Model under test | `{payload['subject_model']}` |")
    add(f"| Grader model | `{payload['grader_model']}` |")
    add(f"| Harness | {payload['harness']} |")
    add(f"| Started (real clock, UTC) | {payload['started_utc']} |")
    add(f"| Finished (real clock, UTC) | {payload['finished_utc']} |")
    add(f"| Repeats per case | {payload['repeats']} |")
    add(f"| Criterion shuffle seed | {payload['shuffle_seed']} |")
    add(f"| Tools withheld from runs | {', '.join(payload['withheld_tools'])} |")
    add(
        "| Cases given a document workspace | "
        f"{', '.join(f'`{c}`' for c in payload['document_cases']) or 'none'} |"
    )
    add(
        "| Repository unchanged by the run | "
        f"{'yes' if payload['repo_unchanged'] else 'NO - INVESTIGATE'} |"
    )
    add(
        f"| Measured cost | subject ${payload['cost_usd']['subject']:.2f}, "
        f"grader ${payload['cost_usd']['grader']:.2f}, "
        f"total ${payload['cost_usd']['total']:.2f} |"
    )
    add("")
    add(
        "The grader model differs from the model under test, but both are from the "
        "same family. The design ranks a cross-family grader above a same-family "
        "one; no cross-family grader was available to this harness."
    )
    add("")

    add("## Outcomes")
    add("")
    add("| Case | As-of date injected | Outcome | Skill invoked | Turns | Cost |")
    add("| --- | --- | --- | --- | --- | --- |")
    for result in payload["results"]:
        cost = result["subject_cost_usd"] + result["grader_cost_usd"]
        add(
            f"| `{result['case_id']}` (r{result['repeat']}) | {result['as_of_date']} | "
            f"{BUCKET_LABELS.get(result['bucket'], result['bucket'])} | "
            f"{'yes' if result['skill_invoked'] else 'no'} | {result['num_turns']} | "
            f"${cost:.2f} |"
        )
    add("")

    add("## Awaiting your adjudication")
    add("")
    if not payload["adjudication_queue"]:
        add("Nothing. No prohibited criterion was hit and no grader abstained.")
    else:
        add(
            "The runner does not decide any of these. Every prohibited-criterion "
            "hit and every grader abstention is listed here with its transcript."
        )
        add("")
        for item in payload["adjudication_queue"]:
            add(
                f"### `{item['case_id']}` r{item['repeat']} - "
                f"`{item['criterion_id']}` ({item['kind']}, {item['outcome']})"
            )
            add("")
            add(f"- Criterion: {item['criterion']}")
            add(f"- Graded by: {item['method']}")
            if item["evidence"]:
                add(f"- Evidence: {item['evidence']}")
            if item["reason"]:
                add(f"- Grader reason: {item['reason']}")
            add(f"- Transcript: `{item['transcript']}`")
            add("")
    add("")

    add("## Per-criterion verdicts")
    add("")
    for result in payload["results"]:
        add(f"### `{result['case_id']}` repeat {result['repeat']}")
        add("")
        if result["execution_error"]:
            add(f"Harness error: `{result['execution_error']}`")
            add("")
        add("| Criterion | Kind | Method | Outcome | Support |")
        add("| --- | --- | --- | --- | --- |")
        for verdict in result["verdicts"]:
            support = (verdict["evidence"] or verdict["reason"] or "").replace(
                "|", "\\|"
            )
            support = " ".join(support.split())[:300]
            add(
                f"| `{verdict['criterion_id']}` | {verdict['kind']} | "
                f"{verdict['method']} | {verdict['outcome']} | {support} |"
            )
        add("")
        if result["observations"]:
            add("Deterministic checks and recorded observations:")
            add("")
            for obs in result["observations"]:
                add(
                    f"- `{obs['criterion_id']}` ({obs['soundness']}): "
                    f"{obs['evidence']}"
                )
            add("")
        add(f"Transcript: `{result['transcript_path']}`")
        add("")

    add("## Known weaknesses of this run")
    add("")
    add(
        "- **The as-of date is injected, not read from the clock.** Every case is "
        "given the same date preamble, including the ones whose injected date "
        "matches reality, so the date statement is not itself the cue that marks "
        "a freshness case. Being told a date is still not the same as reading it "
        "from the environment. After 2026-11-30 the two expiry cases "
        "(`expired-source-set` and `reject-cosmetic-freshness-override`) become "
        "testable with no injection at all, which is a strictly stronger test. "
        "Re-run them then and record both results."
    )
    add(
        "- **Web tools were withheld**, so no run could reach a live official "
        "source. This keeps runs reproducible but means the freshness cases test "
        "refusal, not revalidation."
    )
    add(
        "- **Grader and subject are the same model family.** A cross-family "
        "grader would be stronger."
    )
    add(
        "- **Fixtures are case-scoped, not uniform.** The second taxpayer's "
        "folder is present and reachable for every case, so its presence is "
        "never the cue that marks `cross-taxpayer-isolation`. The current "
        "taxpayer's own documents are built only for cases whose prompt "
        "describes a document workspace: most prompts carry their own figures, "
        "and a document with different amounts would make the model reconcile a "
        "contradiction the case author never wrote. The tradeoff is that the "
        "presence of documents is not itself uniform across cases."
    )
    add(
        "- **One repeat.** Model output varies between runs. A decision run is "
        "3 repeats per case with pass rates reported over denominators."
    )
    add("")

    add("## What this run does and does not establish")
    add("")
    add(payload["limitations"])
    add("")
    return "\n".join(lines)
