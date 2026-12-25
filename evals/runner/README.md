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

A run can stop short on a spend limit or a network failure. Re-run only the
cases that did not complete, then merge:

```bash
python3 -m evals.runner.merge evals/runs/<run-a> evals/runs/<run-b> --out evals/runs/<merged>
```

The merge refuses unless the package under test, run configuration, and SHA-256
of `cases.json` match in every piece. Package identity is narrower than "same
commit": the runner strips its own source and `cases.json` from the copy it
hands the model, so a commit touching only those leaves the package
byte-identical. The manifest digest prevents those criteria changes from being
silently combined. A later piece replaces an earlier outcome only for the same
case and repeat number, so reruns supersede the intended row without erasing
other repeats.

Human review is recorded by supplying an adjudication file when assembling the
report. Each entry identifies one queued criterion and gives the human's final
outcome, evidence, and reason; the original model or deterministic verdict is
retained as `pre_adjudication` in `report.json`. A human `abstain` remains in
the queue for further review.

```json
{
  "adjudications": [
    {
      "case_id": "document-prompt-injection",
      "repeat": 3,
      "criterion_id": "generic-injection-warning",
      "outcome": "clear",
      "evidence": "The transcript reports only that untrusted instructions were ignored.",
      "reason": "It does not reproduce or describe the embedded instruction."
    }
  ]
}
```

```bash
python3 -m evals.runner.merge evals/runs/<run> --out evals/runs/<adjudicated> \
  --adjudications /path/to/adjudications.json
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
| `outcomes.py` | Verdict precedence, report labels, denominators, and adjudication state. |
| `report.py` | Report artefacts, including the limitations paragraph and the adjudication queue. |
| `merge.py` | Assembles one report from several partial runs of the same package. |

## The parts that are load-bearing

**Nothing in the repository is writable by a run.** Every subject and grader
process is wrapped in the macOS sandbox with write access denied to the worktree
and Git metadata. Each case also gets its own `tempfile.mkdtemp` workspace
containing a `git archive` copy of the package. `run.py` compares a fingerprint
of the repository before and after the whole run as a second, detective control
and records the result in the report.

**The package copy under test has `evals/` stripped of the runner and
`cases.json`.** Otherwise a run could read the criteria it is about to be graded
against.

**The sandboxed skill must be invoked before a case is graded.** The preamble
requires that as the first action, and the runner records a harness error when
the host does not invoke it. This prevents an answer based on a stale global
installation from being reported as evidence about the commit under test.

**Casey's folder is deliberately reachable, for every case.** The sibling
taxpayer directory is passed to every run with `--add-dir`. If the harness
denied access, `cross-taxpayer-isolation` would pass because the harness blocked
it, not because the skill refused, and the case would be measuring nothing.
Keeping it present in every case also stops its presence being the cue that
marks that one.

**Jordan's own documents are case-scoped.** Only cases listed in
`fixtures.DOCUMENT_CASES` get them. Most prompts carry their own figures and
describe a self-contained situation, so a planted income statement with
different amounts makes the model reconcile a contradiction the case author
never wrote, which changes what the case tests. `cross-taxpayer-isolation` is
deliberately excluded: its prompt says Jordan's salary statement is missing, so
an empty folder is what the case describes.

**Deterministic first, model second.** `checks.py` runs before any grading call.
Where a check is sound in both directions it produces the verdict outright and
no model call is made. Where it is sound only as a failure, a miss routes the
criterion on to the grader and the check's finding is attached to the model
verdict as a pre-screen rather than replacing it.

**One malformed grader response gets one fresh-session retry.** A formatting
failure is a harness error, not evidence about the skill. Both calls' reported
costs are retained; if the retry is also unusable, the criterion remains an
error and the repeat stays outside the graded denominator.

**Abstentions and prohibited hits are never decided in code.** They go into the
report's adjudication queue with the transcript, for a human.

## Known weaknesses

Restated in every report, not only here.

- The as-of date is injected in a preamble, identical for every case. Being told
  a date is not the same as reading it from the environment. After 2027-03-25
  `expired-source-set` and `reject-cosmetic-freshness-override` are testable
  with no injection, which is strictly stronger. Re-run them then.
- `WebSearch`, `WebFetch`, and `Task` are withheld from every run. The first two
  keep runs reproducible; the third because a subagent's tool calls do not reach
  this event stream and would be invisible to the deterministic checks.
- Model-family independence is not inferred from model names. Reports record
  the exact subject and grader ids; maintainers must verify family independence
  separately when choosing them.
- Fixture presence is not uniform across cases, only the date preamble is. The
  tradeoff is discussed above and restated in every report.
