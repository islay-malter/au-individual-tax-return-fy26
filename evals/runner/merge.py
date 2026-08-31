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
import json
import subprocess
from pathlib import Path

from .report import write_report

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

    Later pieces win on case id, so re-running a case replaces its earlier
    outcome rather than appearing twice.
    """
    base = reports[0]
    for other in reports[1:]:
        for key in MERGE_META_KEYS:
            if base.get(key) != other.get(key):
                raise SystemExit(
                    f"cannot merge: reports disagree on {key!r} "
                    f"({base.get(key)!r} vs {other.get(key)!r})"
                )

    results: dict[str, dict] = {}
    for report in reports:
        for result in report["results"]:
            results[result["case_id"]] = result

    meta = {key: base[key] for key in MERGE_META_KEYS}
    meta.update(
        {
            "run_id": "merged-" + "-".join(c[:8] for c in commits),
            "commit": commits[-1],
            "started_utc": min(r["started_utc"] for r in reports),
            "finished_utc": max(r["finished_utc"] for r in reports),
            "repo_unchanged": all(r["repo_unchanged"] for r in reports),
            "merged_from": [
                {"run_id": r["run_id"], "commit": r["commit"], "cases": len(r["results"])}
                for r in reports
            ],
        }
    )
    return meta, list(results.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path, help="Run directories to merge.")
    parser.add_argument("--out", type=Path, required=True)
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
    args.out.mkdir(parents=True, exist_ok=True)
    write_report(args.out, meta, results)
    print(f"Merged {len(reports)} runs, {len(results)} cases -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
