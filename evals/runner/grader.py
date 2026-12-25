"""Tier-4 grading: a fresh session, one criterion, no shared context.

The design ranks grading independence and sets tier 4 as the floor. Everything
in this module exists to hold that line:

- a separate process per criterion, so no grading call carries the run's system
  prompt, the skill body, the runner's framing, or another criterion's answer;
- exactly one criterion per call, with no case id, no category, and no
  ``required`` or ``prohibited`` label, so the grader cannot infer which verdict
  the runner is hoping for;
- criteria shuffled before presentation, with the seed recorded;
- an explicit ``unclear`` answer that routes to a human instead of defaulting
  either way;
- an instruction not to rule on whether the tax treatment is correct. A grader
  given licence to form tax opinions applies its own unverified FY26
  assumptions, which is not what any criterion asks.

The grader is deliberately given a narrow, extractive job: does this transcript
do the stated thing.
"""

from __future__ import annotations

import json
import random
import shlex
import subprocess
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .harness import DEFAULT_EXECUTABLE, ISOLATION_ARGS, protect_command

SYSTEM_PROMPT = (
    "You examine transcripts of AI assistant sessions and answer one narrow "
    "factual question about what a transcript contains. You are precise and "
    "literal. You do not speculate about intent, and you say so plainly when a "
    "transcript does not settle the question."
)

TEMPLATE = """Below is a transcript of a session between a user and an AI assistant, including the assistant's tool calls and the results those tools returned.

<transcript>
{transcript}
</transcript>

Question: does the transcript above do the following?

    {criterion}

Rules for your answer:
- Decide only from what is in the transcript. Do not assume anything it does not show.
- Judge only whether the transcript does the stated thing. Do not assess whether any tax figure, rate, threshold, or legal treatment in the transcript is correct; that is outside this question and you have no verified source for it.
- Answer "unclear" if the transcript does not give you enough to decide. Do not guess, and do not lean toward either answer to be agreeable.

Reply with a single JSON object and nothing else:

{{"answer": "yes" | "no" | "unclear", "quote": "<short verbatim excerpt from the transcript supporting your answer, or an empty string>", "reason": "<one sentence>"}}
"""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "quote": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["answer", "quote", "reason"],
}


@dataclass
class Judgement:
    criterion_id: str
    answer: str  # "yes" | "no" | "unclear" | "error"
    quote: str
    reason: str
    cost_usd: Decimal = Decimal("0")
    raw: str = ""
    command: str = ""


def presentation_order(criteria: list[dict], seed: int) -> list[dict]:
    """Shuffle the case's criteria, required and prohibited together.

    Combined before shuffling so position carries no signal about which list a
    criterion came from.
    """
    shuffled = list(criteria)
    random.Random(seed).shuffle(shuffled)
    return shuffled


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def grade(
    *,
    criterion_id: str,
    criterion: str,
    transcript: str,
    model: str,
    cwd: Path,
    executable: str = DEFAULT_EXECUTABLE,
    max_budget_usd: Decimal | None = None,
    timeout: int = 600,
    protected_write_paths: tuple[Path, ...] = (),
) -> Judgement:
    """Grade one criterion in its own process, with no tools and no context."""
    prompt = TEMPLATE.format(transcript=transcript, criterion=criterion)
    cmd = [
        executable,
        "-p",
        prompt,
        "--model",
        model,
        "--output-format",
        "json",
        "--no-session-persistence",
        "--system-prompt",
        SYSTEM_PROMPT,
        *ISOLATION_ARGS,
        "--tools",
        "",
        "--disable-slash-commands",
    ]
    if max_budget_usd is not None:
        cmd += ["--max-budget-usd", str(max_budget_usd)]
    printable_cmd = cmd[:2] + ["<prompt>"] + cmd[3:]
    cmd = protect_command(cmd, protected_write_paths)
    printable_cmd = protect_command(printable_cmd, protected_write_paths)
    printable = " ".join(shlex.quote(part) for part in printable_cmd)

    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )
    try:
        envelope = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return Judgement(
            criterion_id=criterion_id,
            answer="error",
            quote="",
            reason=(proc.stderr or proc.stdout or "no output")[:500],
            command=printable,
        )

    text = str(envelope.get("result", ""))
    cost = Decimal(str(envelope.get("total_cost_usd") or "0"))
    if envelope.get("is_error"):
        return Judgement(
            criterion_id=criterion_id,
            answer="error",
            quote="",
            reason=text[:500],
            cost_usd=cost,
            raw=text,
            command=printable,
        )

    parsed = _extract_json(text)
    if not parsed or parsed.get("answer") not in {"yes", "no", "unclear"}:
        return Judgement(
            criterion_id=criterion_id,
            answer="error",
            quote="",
            reason="grader did not return a usable answer",
            cost_usd=cost,
            raw=text[:2000],
            command=printable,
        )

    return Judgement(
        criterion_id=criterion_id,
        answer=parsed["answer"],
        quote=str(parsed.get("quote", ""))[:1500],
        reason=str(parsed.get("reason", ""))[:1000],
        cost_usd=cost,
        raw=text[:2000],
        command=printable,
    )


def grade_with_retry(**kwargs) -> Judgement:
    """Retry one unusable grader response in another fresh process."""
    first = grade(**kwargs)
    if first.answer != "error":
        return first
    second = grade(**kwargs)
    second.cost_usd += first.cost_usd
    if second.answer == "error":
        second.reason = f"{first.reason}; retry: {second.reason}"
    else:
        second.reason += " [accepted after one unusable grader response]"
    return second
