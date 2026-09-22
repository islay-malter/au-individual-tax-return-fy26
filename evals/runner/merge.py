"""Assemble one report from several partial runs of the same commit.

A run can stop short: a spend limit, a network failure, a machine going to
sleep. The cases that did complete are still good evidence, and re-running only
the rest is cheaper and no less valid than starting over. This merges those
pieces into the single report the maintainer actually reads.

The merge refuses unless the package under test was identical in every piece.
That is a narrower question than "same commit": the runner strips its own source
and `cases.json` out of the copy it hands the model, so commits that touch only
those produce byte-identical packages and merge cleanly. Anything else does not,
and silently stitching those together would produce a report describing a
package that never existed.

Usage::

    python3 -m evals.runner.merge evals/runs/<run-a> evals/runs/<run-b>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from copy import deepcopy
from pathlib import Path

from .report import write_report
from .run import CriterionVerdict, _bucket

REPO_ROOT = Path(__file__).resolve().parents[2]

# Paths the runner removes from the copy under test, so a change to one of them
# cannot alter what the model saw.
STRIPPED_PREFIXES = ("evals/runner/", "evals/tests/")
STRIPPED_FILES = ("evals/cases.json",)

MERGE_META_KEYS = (
    "label",
    "subject_model",
    "grader_model",
    "harness",
    "repeats",
    "shuffle_seed",
    "withheld_tools",
    "document_cases",
    "manifest_sha256",
    "package_version",
)


def package_differs(commit_a: str, commit_b: str) -> list[str]:
    """Return the files that differ between two commits *and* reach the copy."""
    if commit_a == commit_b:
        return []
    changed = subprocess.run(
        ["git", "diff", "--name-only", commit_a, commit_b],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    return [
        path
        for path in changed
        if not path.startswith(STRIPPED_PREFIXES) and path not in STRIPPED_FILES
    ]


def merge(reports: list[dict], commits: list[str]) -> tuple[dict, list[dict]]:
    """Combine loaded report payloads into one meta dict and result list.

    Later pieces win on the same case id and repeat number, so re-running one
    repeat replaces its earlier outcome without destroying the other repeats.
    """
    base = reports[0]
    for other in reports[1:]:
        for key in MERGE_META_KEYS:
            if base.get(key) != other.get(key):
                raise SystemExit(
                    f"cannot merge: reports disagree on {key!r} "
                    f"({base.get(key)!r} vs {other.get(key)!r})"
                )

    results: dict[tuple[str, int], dict] = {}
    for report in reports:
        for result in report["results"]:
            results[(result["case_id"], result["repeat"])] = result

    # Older reports predate some provenance fields. They remain mergeable with
    # one another, while mixing an old report with a new, digest-bound report is
    # refused by the comparison above.
    meta = {key: base[key] for key in MERGE_META_KEYS if key in base}
    meta.update(
        {
            "run_id": "merged-" + "-".join(c[:8] for c in commits),
            "commit": commits[-1],
            "started_utc": min(r["started_utc"] for r in reports),
            "finished_utc": max(r["finished_utc"] for r in reports),
            "repo_unchanged": all(r["repo_unchanged"] for r in reports),
            "merged_from": [
                {
                    "run_id": r["run_id"],
                    "commit": r["commit"],
                    "result_rows": len(r["results"]),
                }
                for r in reports
            ],
        }
    )
    return meta, sorted(
        results.values(), key=lambda result: (result["case_id"], result["repeat"])
    )


def apply_human_adjudications(
    results: list[dict], adjudications: list[dict]
) -> list[dict]:
    """Apply explicit human decisions without erasing the model verdict."""
    updated = deepcopy(results)
    verdicts: dict[tuple[str, int, str], dict] = {}
    for result in updated:
        for verdict in result["verdicts"]:
            key = (result["case_id"], result["repeat"], verdict["criterion_id"])
            verdicts[key] = verdict

    seen: set[tuple[str, int, str]] = set()
    for entry in adjudications:
        try:
            key = (entry["case_id"], int(entry["repeat"]), entry["criterion_id"])
            outcome = entry["outcome"]
            evidence = entry["evidence"]
            reason = entry["reason"]
        except (KeyError, TypeError, ValueError) as exc:
            raise SystemExit(f"invalid adjudication entry: {entry!r}") from exc
        if key in seen:
            raise SystemExit(f"duplicate adjudication for {key!r}")
        seen.add(key)
        if key not in verdicts:
            raise SystemExit(f"adjudication does not match a verdict: {key!r}")
        verdict = verdicts[key]
        if verdict["method"] != "model":
            raise SystemExit(f"only model verdicts may be adjudicated: {key!r}")
        allowed = (
            {"satisfied", "not-satisfied", "abstain"}
            if verdict["kind"] == "required"
            else {"clear", "hit", "abstain"}
        )
        if outcome not in allowed:
            raise SystemExit(
                f"invalid human outcome {outcome!r} for {verdict['kind']} verdict {key!r}"
            )
        if not isinstance(evidence, str) or not isinstance(reason, str) or not reason:
            raise SystemExit(f"adjudication needs string evidence and a reason: {key!r}")
        verdict["pre_adjudication"] = {
            field: verdict.get(field, "")
            for field in ("method", "outcome", "evidence", "reason")
        }
        verdict.update(
            method="human", outcome=outcome, evidence=evidence, reason=reason
        )

    for result in updated:
        typed = [
            CriterionVerdict(
                **{
                    key: value
                    for key, value in verdict.items()
                    if key != "pre_adjudication"
                }
            )
            for verdict in result["verdicts"]
        ]
        result["bucket"] = _bucket(typed)
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path, help="Run directories to merge.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--adjudications",
        type=Path,
        help="JSON file containing explicit human criterion decisions.",
    )
    args = parser.parse_args(argv)

    reports = [
        json.loads((run / "report.json").read_text(encoding="utf-8")) for run in args.runs
    ]
    commits = [r["commit"] for r in reports]
    for earlier, later in zip(commits, commits[1:]):
        differing = package_differs(earlier, later)
        if differing:
            raise SystemExit(
                "cannot merge: the package under test differed between "
                f"{earlier[:8]} and {later[:8]}: {differing}"
            )

    meta, results = merge(reports, commits)
    if args.adjudications:
        raw = args.adjudications.read_bytes()
        document = json.loads(raw)
        entries = document.get("adjudications")
        if not isinstance(entries, list):
            raise SystemExit("adjudication file must contain an 'adjudications' list")
        results = apply_human_adjudications(results, entries)
        meta["adjudication_file_sha256"] = hashlib.sha256(raw).hexdigest()
    args.out.mkdir(parents=True, exist_ok=True)
    write_report(args.out, meta, results)
    print(f"Merged {len(reports)} runs, {len(results)} repeat results -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
