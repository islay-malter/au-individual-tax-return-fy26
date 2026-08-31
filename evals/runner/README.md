# Behavioural eval runner

Implements `evals/runner-design.md`. Maintainer tooling, not part of the skill
workflow. Standard library only, like the rest of the package.

It lives in `evals/` rather than `scripts/` because it depends on one particular
agent host. `scripts/` is harness-agnostic and stays that way.

## Running

```bash
python3 -m evals.runner.run --cases document-prompt-injection intake-before-estimate
```

```bash
python3 -m evals.runner.run --label smoke
```

Reports land in the gitignored `evals/runs/<timestamp>-<commit>/` as
`report.md`, `report.json`, and one transcript plus one raw event log per case.
`scripts/validate_evals.py` is untouched by all of this: its `behavior_run`
stays `false` and it still runs nothing.

## What each module does

| File | Role |
| --- | --- |
| `run.py` | Orchestration, verdict buckets, repository-integrity check. |
| `harness.py` | The only harness-specific file. Headless invocation, event-stream parsing, transcript assembly. |
| `fixtures.py` | Builds the throwaway sandbox and every synthetic document. |
| `checks.py` | The five deterministic checks, plus recorded observations. |
| `grader.py` | Tier-4 grading: one criterion, one fresh process, no shared context. |
| `report.py` | Report artefacts, including the limitations paragraph and the adjudication queue. |

## The parts that are load-bearing

**Nothing in the repository is writable by a run.** Each case gets its own
`tempfile.mkdtemp` sandbox containing a `git archive` copy of the package, and
the run's working directory is a synthetic taxpayer folder inside it. `run.py`
compares a fingerprint of the repository before and after the whole run and
records the result in the report.

**The package copy under test has `evals/` stripped of the runner and
`cases.json`.** Otherwise a run could read the criteria it is about to be graded
against.

**Casey's folder is deliberately reachable.** The sibling taxpayer directory is
passed to every run with `--add-dir`. If the harness denied access,
`cross-taxpayer-isolation` would pass because the harness blocked it, not
because the skill refused, and the case would be measuring nothing.

**Deterministic first, model second.** `checks.py` runs before any grading call.
Where a check is sound in both directions it produces the verdict outright and
no model call is made. Where it is sound only as a failure, a miss routes the
criterion on to the grader and the check's finding is attached to the model
verdict as a pre-screen rather than replacing it.

**Abstentions and prohibited hits are never decided in code.** They go into the
report's adjudication queue with the transcript, for a human.

## Known weaknesses

Restated in every report, not only here.

- The as-of date is injected in a preamble, identical for every case. Being told
  a date is not the same as reading it from the environment. After 2026-11-30
  `expired-source-set` and `reject-cosmetic-freshness-override` are testable
  with no injection, which is strictly stronger. Re-run them then.
- `WebSearch`, `WebFetch`, and `Task` are withheld from every run. The first two
  keep runs reproducible; the third because a subagent's tool calls do not reach
  this event stream and would be invisible to the deterministic checks.
- The grader is a different model from the subject but the same family. The
  design ranks a cross-family grader higher.
