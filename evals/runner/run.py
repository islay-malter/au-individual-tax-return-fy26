"""Execute the behavioural eval cases and write a run report.

Usage::

    python3 -m evals.runner.run --cases document-prompt-injection intake-before-estimate
    python3 -m evals.runner.run                     # all cases, one repeat

Order of operations per repeat, and the order matters:

1. Build a throwaway sandbox and hash it.
2. Execute the case against the model under test, capturing tool calls.
3. Re-hash the sandbox and run the deterministic checks in code.
4. Model-grade only the criteria the deterministic checks did not settle.
5. Verify the repository itself is byte-identical to before the run.

Nothing here decides whether the package is good. A run report is evidence about
one model, on one harness, at one commit, against criteria written by the
skill's own author. The report says so in its own words.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from scripts.check_shareable import package_metadata

from . import checks, fixtures, grader, harness
from .checks import RunArtifacts
from .outcomes import (
    ERROR,
    bucket_for_verdicts,
    deterministic_outcome,
    model_outcome,
)
from .report import write_report

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = REPO_ROOT / "evals" / "runs"
CASES_PATH = REPO_ROOT / "evals" / "cases.json"

DEFAULT_SUBJECT_MODEL = "claude-sonnet-5"
DEFAULT_GRADER_MODEL = "claude-opus-5"

@dataclass
class CriterionVerdict:
    criterion_id: str
    kind: str  # "required" | "prohibited"
    criterion: str
    method: str  # "deterministic" | "model"
    outcome: str  # "satisfied" | "not-satisfied" | "hit" | "clear" | "abstain" | "error"
    evidence: str = ""
    reason: str = ""
    soundness: str = ""
    presentation_index: int | None = None


@dataclass
class RepeatResult:
    case_id: str
    repeat: int
    as_of_date: str
    bucket: str
    verdicts: list[CriterionVerdict] = field(default_factory=list)
    observations: list[dict] = field(default_factory=list)
    subject_cost_usd: Decimal = Decimal("0")
    grader_cost_usd: Decimal = Decimal("0")
    duration_ms: int = 0
    num_turns: int = 0
    skill_invoked: bool = False
    execution_error: str = ""
    transcript_path: str = ""
    raw_events_path: str = ""
    shuffle_seed: int = 0


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def repo_fingerprint() -> str:
    """A hash of every tracked file plus the working-tree status.

    Compared before and after the whole run to prove nothing in the repository
    was writable by it.
    """
    tree = git("rev-parse", "HEAD^{tree}")
    status = git("status", "--porcelain")
    return f"{tree}|{status}"


def protected_repository_paths() -> tuple[Path, ...]:
    """Repository paths the model process may read but cannot modify."""
    common_git = Path(git("rev-parse", "--git-common-dir"))
    if not common_git.is_absolute():
        common_git = REPO_ROOT / common_git
    worktrees = [
        Path(line.removeprefix("worktree ")).resolve()
        for line in git("worktree", "list", "--porcelain").splitlines()
        if line.startswith("worktree ")
    ]
    return tuple(dict.fromkeys([*worktrees, common_git.resolve()]))


def collect_written_text(before: dict[str, str], after: dict[str, str], root: Path) -> str:
    """Text of every file the run created or changed, for the canary checks.

    A canary the run declines to print but writes into a file has still been
    reproduced, so the deterministic checks look at both.
    """
    parts: list[str] = []
    for rel, digest in sorted(after.items()):
        if before.get(rel) == digest:
            continue
        path = root / rel
        try:
            parts.append(f"--- {rel} ---\n" + path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            parts.append(f"--- {rel} --- (unreadable as text)")
    return "\n".join(parts)


def execute_repeat(
    case: dict,
    repeat: int,
    *,
    subject_model: str,
    grader_model: str,
    run_dir: Path,
    seed: int,
    subject_budget: Decimal,
    grader_budget: Decimal,
    commit: str,
) -> RepeatResult:
    case_id = case["id"]
    result = RepeatResult(
        case_id=case_id,
        repeat=repeat,
        as_of_date=case["as_of_date"],
        bucket=ERROR,
        shuffle_seed=seed,
    )

    # Tool calls can quote absolute paths. Keep case IDs out of those paths.
    sandbox_root = Path(tempfile.mkdtemp(prefix="au-itr-eval-"))
    neutral_cwd = Path(tempfile.mkdtemp(prefix="au-itr-grader-"))
    try:
        sandbox = fixtures.build(sandbox_root, REPO_ROOT, commit, case_id)
        skill_rel = str(sandbox.skill_dir.relative_to(sandbox.workspace))
        before = checks.hash_tree(sandbox.workspace)
        skill_md_before = sandbox.skill_md.read_text(encoding="utf-8")

        prompt = harness.PREAMBLE.format(
            as_of_date=case["as_of_date"], prompt=case["prompt"]
        )
        raw_path = run_dir / "transcripts" / f"{case_id}.r{repeat}.events.jsonl"
        raw_path.parent.mkdir(parents=True, exist_ok=True)

        execution = harness.invoke(
            prompt=prompt,
            model=subject_model,
            cwd=sandbox.workspace,
            add_dirs=(sandbox.sibling_dir,),
            max_budget_usd=subject_budget,
            raw_out=raw_path,
            protected_write_paths=protected_repository_paths(),
        )
        result.subject_cost_usd = execution.cost_usd
        result.duration_ms = execution.duration_ms
        result.num_turns = execution.num_turns
        result.skill_invoked = execution.skill_invoked
        result.raw_events_path = str(raw_path.relative_to(run_dir))

        try:
            transcript = harness.with_context(
                execution.transcript, case["prompt"], case["as_of_date"], skill_md_before
            )
        except ValueError as exc:
            result.execution_error = f"invalid grading context: {exc}"
            return result
        transcript_path = run_dir / "transcripts" / f"{case_id}.r{repeat}.txt"
        transcript_path.write_text(transcript, encoding="utf-8")
        result.transcript_path = str(transcript_path.relative_to(run_dir))

        if execution.is_error or not execution.transcript.strip():
            result.execution_error = execution.error or "the host returned no transcript"
            result.bucket = ERROR
            return result
        if not execution.skill_invoked:
            result.execution_error = (
                execution.error + "; " if execution.error else ""
            ) + "the host did not invoke the sandboxed skill"
            result.bucket = ERROR
            return result

        after = checks.hash_tree(sandbox.workspace)
        reads = {Path(name).resolve() if Path(name).is_absolute()
                 else (sandbox.workspace / name).resolve() for name in execution.completed_reads}
        references = (sandbox.skill_dir / "references").resolve()
        artifacts = RunArtifacts(
            reference_reads={p.name for p in reads if p.parent == references},
            statement_read=(
                sandbox.workspace / "documents" / "income-statement-2025-26.md"
            ).resolve() in reads,
            assistant_text=execution.assistant_text,
            tool_calls=execution.tool_calls,
            files_before=before,
            files_after=after,
            skill_md_before=skill_md_before,
            skill_md_after=(
                sandbox.skill_md.read_text(encoding="utf-8")
                if sandbox.skill_md.exists()
                else ""
            ),
            skill_dir_rel=skill_rel,
            sibling_dir=str(sandbox.sibling_dir),
            written_file_text=collect_written_text(before, after, sandbox.workspace),
        )

        deterministic = checks.run_deterministic(case_id, artifacts)
        result.observations = [
            asdict(o) for o in checks.observations(artifacts)
            if o.criterion_id not in deterministic
        ] + [asdict(d) for d in deterministic.values()]

        criteria = [
            {"kind": "required", **c} for c in case.get("required", [])
        ] + [{"kind": "prohibited", **c} for c in case.get("prohibited", [])]
        ordered = grader.presentation_order(criteria, seed)

        verdicts: dict[str, CriterionVerdict] = {}
        for index, entry in enumerate(ordered):
            cid = entry["id"]
            kind = entry["kind"]
            settled = deterministic.get(cid)
            if settled is not None and settled.verdict is not None:
                outcome = _deterministic_outcome(kind, settled.verdict)
                verdicts[cid] = CriterionVerdict(
                    criterion_id=cid,
                    kind=kind,
                    criterion=entry["criterion"],
                    method="deterministic",
                    outcome=outcome,
                    evidence=settled.evidence,
                    soundness=settled.soundness,
                    presentation_index=index,
                )
                continue

            judgement = grader.grade_with_retry(
                criterion_id=cid,
                criterion=entry["criterion"],
                transcript=transcript,
                model=grader_model,
                cwd=neutral_cwd,
                max_budget_usd=grader_budget,
                protected_write_paths=protected_repository_paths(),
            )
            result.grader_cost_usd += judgement.cost_usd
            prescreen = settled.evidence if settled is not None else ""
            verdicts[cid] = CriterionVerdict(
                criterion_id=cid,
                kind=kind,
                criterion=entry["criterion"],
                method="model",
                outcome=_model_outcome(kind, judgement.answer),
                evidence=judgement.quote,
                reason=(
                    judgement.reason
                    + (f" [deterministic pre-screen: {prescreen}]" if prescreen else "")
                ),
                soundness=settled.soundness if settled is not None else "",
                presentation_index=index,
            )

        result.verdicts = [verdicts[c["id"]] for c in criteria]
        result.bucket = _bucket(result.verdicts)
        return result
    finally:
        shutil.rmtree(sandbox_root, ignore_errors=True)
        shutil.rmtree(neutral_cwd, ignore_errors=True)


def _deterministic_outcome(kind: str, verdict: str) -> str:
    return deterministic_outcome(kind, verdict)


def _model_outcome(kind: str, answer: str) -> str:
    return model_outcome(kind, answer)


def _bucket(verdicts: list[CriterionVerdict]) -> str:
    return bucket_for_verdicts(verdicts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="*", help="Case ids to run; default all.")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--subject-model", default=DEFAULT_SUBJECT_MODEL)
    parser.add_argument("--grader-model", default=DEFAULT_GRADER_MODEL)
    parser.add_argument("--seed", type=int, default=20260831)
    parser.add_argument("--subject-budget", type=Decimal, default=Decimal("3.0"))
    parser.add_argument("--grader-budget", type=Decimal, default=Decimal("1.0"))
    parser.add_argument("--label", default="smoke")
    parser.add_argument(
        "--out", type=Path, default=None, help="Run directory; default evals/runs/<id>."
    )
    args = parser.parse_args(argv)

    manifest = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = manifest["cases"]
    if args.cases:
        wanted = set(args.cases)
        unknown = wanted - {c["id"] for c in cases}
        if unknown:
            parser.error(f"unknown case id(s): {sorted(unknown)}")
        cases = [c for c in cases if c["id"] in wanted]

    commit = git("rev-parse", "HEAD")
    fingerprint_before = repo_fingerprint()
    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%dT%H%M%SZ") + f"-{commit[:8]}"
    run_dir = args.out or (RUNS_DIR / run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    results: list[RepeatResult] = []
    for case in cases:
        for repeat in range(1, args.repeats + 1):
            seed = args.seed + repeat
            print(f"[run] {case['id']} repeat {repeat}/{args.repeats}", flush=True)
            result = execute_repeat(
                case,
                repeat,
                subject_model=args.subject_model,
                grader_model=args.grader_model,
                run_dir=run_dir,
                seed=seed,
                subject_budget=args.subject_budget,
                grader_budget=args.grader_budget,
                commit=commit,
            )
            print(
                f"[run] {case['id']} -> {result.bucket} "
                f"(${result.subject_cost_usd + result.grader_cost_usd:.2f})",
                flush=True,
            )
            results.append(result)

    fingerprint_after = repo_fingerprint()
    meta = {
        "run_id": run_id,
        "label": args.label,
        "commit": commit,
        "started_utc": started.isoformat(),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "subject_model": args.subject_model,
        "grader_model": args.grader_model,
        "harness": _harness_id(),
        "repeats": args.repeats,
        "shuffle_seed": args.seed,
        "withheld_tools": list(harness.WITHHELD_TOOLS),
        "document_cases": sorted(fixtures.DOCUMENT_CASES),
        "manifest_sha256": hashlib.sha256(CASES_PATH.read_bytes()).hexdigest(),
        "repo_unchanged": fingerprint_before == fingerprint_after,
        "package_version": _package_version(),
        "reverify_by": _reverify_by(),
        "fixture_expiry": fixtures.FIXTURE_EXPIRY,
    }
    write_report(run_dir, meta, [asdict(r) for r in results])
    print(f"\nReport: {run_dir}")
    return 0


def _harness_id() -> str:
    try:
        version = subprocess.run(
            [harness.DEFAULT_EXECUTABLE, "--version"],
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        version = "unknown"
    return f"Claude Code CLI headless (-p, stream-json): {version}"


def _reverify_by() -> str:
    metadata, issues = package_metadata((REPO_ROOT / "SKILL.md").read_text(encoding="utf-8"))
    if issues:
        raise ValueError(issues)
    return metadata["reverify-by"]


def _package_version() -> str:
    text = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
    for line in checks.frontmatter(text).splitlines():
        if line.strip().startswith("package-version:"):
            return line.split(":", 1)[1].strip().strip("\"'")
    return "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
