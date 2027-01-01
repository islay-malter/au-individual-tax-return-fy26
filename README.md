# AU Individual Tax Return FY26

Prepare your Australian individual tax return for 1 July 2025 to 30 June 2026.

## Start here

Paste this into a new Codex chat with no documents attached.

```text
https://github.com/islay-malter/au-individual-tax-return-fy26

Please review and install this skill, then use it to help me prepare my FY26 tax return.
```

Codex will use the records you provide to build a personalised checklist. It will ask for up to three things you can act on at a time and keep track of outstanding items separately. Never share your TFN, passwords or one-time codes.

[Using Claude or installing manually?](#install)

This skill helps you prepare for myTax or a registered tax agent. It does not lodge returns or provide tax advice.

**Version 0.5.2** · Sources reviewed **25 December 2026** · Recheck by **25 March 2027**. After that date, the skill can still organise evidence, but calculations must wait until the official sources are rechecked and [the skill is updated](SKILL.md).

## What This Does Differently

Three deliberate constraints. A reviewer has proposed removing each of them at some point.

- **No tax calculator.** No script here performs financial arithmetic. A model estimate stays labelled `Unchecked model-produced working scenario` until an independent comparison confirms matching inputs and material assumptions and resolves any differences.
- **No identifiers, no amounts.** The profile can include a display name, occupation, employer names, a dependant count and answers to intake questions. There is no field for a TFN, ABN, bank details, or a dollar figure. Those stay in the taxpayer's own working folder and never enter this repository. `.gitignore` and `scripts/check_shareable.py` are privacy controls, not tidiness.
- **The expiry is checked, not just declared.** Advancing `reverify-by` in the frontmatter alone is not enough: the preflight requires the same date to appear in the rates and sources references, and `evals/cases.json` carries a behavioural case for the cosmetic-bump failure mode. This catches a metadata-only bump. It cannot prove the sources were actually re-opened, since a determined editor can change all three files, so the maintainer rule in `AGENTS.md` still governs.

## Why It Is Built This Way

In April 2026 the ATO warned taxpayers about acting on AI-generated tax information. Assistant Commissioner Anita Challen cautioned that such tools may draw on tax laws "from outside of Australia or outdated sources" ([media release](https://www.ato.gov.au/media-centre/from-hacks-to-half-truths-ato-warns-of-tax-time-misinformation-and-reveals-focus-areas), 27 April 2026).

Those are the two failure modes this package is designed against. The FY26-only scope addresses the first; the enforced expiry gate addresses the second. Neither makes the output correct; you remain accountable for what you lodge.

**If you are a registered tax agent or BAS agent**, using AI in the provision of tax agent services does not reduce your obligations under the Tax Agent Services Act 2009 and the Code of Professional Conduct. See [TPB(GS) 55/2026](https://www.tpb.gov.au/tpbgs-552026-use-artificial-intelligence-and-code-professional-conduct) (issued 22 July 2026), which covers competence, reasonable care, confidentiality, record keeping, professional judgement, and supervision. This package is a preparation aid; it does not discharge any of them.

## Install

Download the [v0.5.2 install ZIP](https://github.com/islay-malter/au-individual-tax-return-fy26/releases/download/v0.5.2/au-individual-tax-return-fy26-v0.5.2.zip) from the [v0.5.2 release](https://github.com/islay-malter/au-individual-tax-return-fy26/releases/tag/v0.5.2). The automatic source archives also include maintainer files.

**Codex** can [get started from the repository link](#start-here). When installing, use the named ZIP, verify it against `SHA256SUMS` and run the [install check](#validate-before-sharing).

In [Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude), open Plugins, choose Add and then Upload plugin. Select the ZIP and enable the skill. If you see Customize instead, open Skills and use the upload option there.

For local installation, extract the install ZIP or clone the repository.

```bash
git clone https://github.com/islay-malter/au-individual-tax-return-fy26.git
```

Keep the folder name `au-individual-tax-return-fy26` and ensure `SKILL.md` is at the folder root. Place the complete folder in your agent's skills directory:

```text
~/.agents/skills/au-individual-tax-return-fy26/
```

If your harness does not read `~/.agents/skills` yet, copy the same folder to whichever directory it does read:

```text
~/.claude/skills/au-individual-tax-return-fy26/
~/.codex/skills/au-individual-tax-return-fy26/
```

Restart or refresh the Agent Skills host if it does not discover the skill immediately.

`agents/openai.yaml` supplies an optional display name, colour, and default prompt for hosts that read it. The source check permits its omission. The official ZIP inventory requires it even on hosts that ignore it.

## Safe First Use

Start with the intake and evidence checklist. Confirm the taxpayer and the `2025-26` income year before applying any settings.

When new evidence arrives, resume from the existing working papers. The accountant handover identifies the current assessment, explains corrections and highlights outstanding checks. An earlier arithmetic check covers only the inputs and assumptions compared at the time.

- Keep taxpayer profiles, tax documents, and generated outputs outside this repository and distributable skill folder.
- Never commit or share `config/`, `*.local.json`, taxpayer documents, or generated assessments.
- A private `config/client-profile.local.json` is supported only as a local, current-taxpayer file; it is ignored by Git and rejected by the shareability preflight.
- Redact TFNs, myGov credentials, MFA codes, passwords, full bank identifiers, and unrelated identity or medical information.

Models can repeat sensitive text in replies and tool calls. Redact documents locally before sharing them and review any output before passing it on.

Existing v1 profiles still work. Confirm any missing answers about separate health policies and first home super saver releases. The foreign-assets question includes exactly A$50,000.

See [`references/privacy-and-configuration.md`](references/privacy-and-configuration.md) before using a local profile.

## Calculation Limitation

The package does not include a deterministic tax calculator. Unless a separate deterministic tool is explicitly used and named, estimates are model-produced working scenarios. Each estimate must show its inputs, formulas, intermediate components and reconciliation. An independent recomputation, myTax comparison or registered-tax-agent result can verify the arithmetic only for the inputs and material assumptions confirmed to match. If either is uncertain, record any balance agreement and retain `Unchecked model-produced working scenario` pending confirmation.

Complex or uncertain residency, foreign-tax, ESS, crypto, trust, rental, business, deceased-estate, and unusual CGT cases require registered-tax-agent review.

## Validate Before Sharing

For the install ZIP, extract it and run `python3 -B scripts/check_shareable.py . --install --strict` inside the skill folder. The following maintainer checks require a full source checkout.

```bash
python3 -B -m unittest discover -s tests
```

```bash
python3 -B scripts/validate_evals.py evals/cases.json
```

```bash
python3 scripts/check_shareable.py .
```

The separate maintainer suite (`python3 -B -m unittest discover -s evals/tests -t .`) needs Git history. The preflight reports three groups.

- **Blocking findings**: private config, taxpayer documents, possible identifiers, missing files, and an expired source set. These always fail the check.
- **Advisories**: build artefacts such as `__pycache__` and `.DS_Store`. Delete them; `--strict` fails on them.
- **Notes**: untracked harness-local directories such as `.claude/`. Any checkout an agent host has run in may contain one, and `git archive` excludes untracked state, so these are reported for review when archiving by hand and never fail the check, including under `--strict`. A force-tracked file under one of these directories is blocking because it would enter the archive.

Add `--strict` when building a release archive, or `--json` for machine-readable output.

The preflight also checks that the verification date in `SKILL.md` matches the date stated in the rates and sources references, so a metadata-only freshness bump cannot pass.

`validate_evals.py` checks the structure and coverage of the behavioural eval manifest in [`evals/cases.json`](evals/cases.json); it does not run the model, so a clean result only confirms the cases are well-formed, not that the skill currently passes them. The harness-specific runner in [`evals/runner/`](evals/runner/) executes the cases and grades each criterion in a fresh context as specified by [`evals/runner-design.md`](evals/runner-design.md). Its reports are gitignored build artefacts with commit, model, repeat, cost, and adjudication provenance; never restate a structural validation or a smoke run as “the skill passes.” Review the final file list manually before publishing or sharing it.

## Building A Share Archive

From a clean checkout of the reviewed commit, run the following command. It builds the install ZIP from the explicit file list with `git archive` and checks the paths, contents and extracted package before writing. It refuses to overwrite an existing ZIP.

```bash
python3 -B scripts/build_release.py ../au-individual-tax-return-fy26-v0.5.2.zip
```

Review the contents manually as well. Never redistribute a used skill directory or a local taxpayer workspace.

## Licence

Released under the [MIT Licence](LICENSE).
