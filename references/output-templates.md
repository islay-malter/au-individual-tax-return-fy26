# FY26 Output Templates

Adapt these structures to the facts. Prefer a display name or initials and omit sensitive identifiers.

## File Checklist

`scripts/build_file_checklist.py` emits exactly this structure from a profile. Match it when writing a checklist by hand, so a generated and a hand-written checklist are interchangeable.

```markdown
# FY26 ITR File Checklist

Taxpayer display name:
Income year: 2025-26
Prepared:

This checklist supports preparation and registered-tax-agent review. It is not tax advice.

## Evidence To Obtain Or Reconcile

| Item | Why needed | Status |
|---|---|---|

## Conditional Evidence

| Item | Why needed | Status |
|---|---|---|

## Review Gates

-

## Next Intake Questions

1.
2.
3.
```

The generated checklist is an initial inventory. Omit `Review Gates` when nothing has triggered one. Reconcile each status against the records before delivery. Replace initial instructions such as `Obtain` with current ownership and status as evidence arrives. Use the same zero to three immediate requests as chat. Defer the rest. Keep pending, unavailable and accountant-held items out of the taxpayer's action list.

## Source Register

```markdown
# FY26 ITR Source Register

| Area / label | Source | Page / row | Amount / detail | Evidence class | Reconciliation | Retention reason / review date | Confidence / notes |
|---|---|---|---:|---|---|---|---|
```

## Pre-Fill Reconciliation

```markdown
# FY26 Pre-Fill Reconciliation

Pre-fill source: Official agent report / myTax pre-filled data / Saved myTax draft / Not available
Generated or downloaded:

| Return area / label | Pre-fill amount | Issuer/source amount | Difference | Resolution / owner |
|---|---:|---:|---:|---|
```

## Working Assessment

```markdown
# Australian Individual Tax Return Working Assessment - FY26

Prepared for:
Income year: 2025-26
Prepared on:
Status: Preliminary / Source-reconciled / Ready for registered-tax-agent review
Arithmetic status: Unchecked model-produced working scenario / Independently checked
Independent check: Not performed / Pending confirmation / Method, reviewer or system and comparison date
Calculation method: model-produced; no deterministic calculator was used.
Independent verification required: recompute independently, compare with myTax, or have a registered tax agent review before relying on this result.

This is a working preparation and review document, not tax advice.

## Executive Summary

Give the status, key assumptions and unresolved issues. For a new estimate, point to the calculation below without previewing the result.

## Material Assumptions And Exclusions

## Evidence Reviewed

## Missing Evidence Or Facts

## Income Reconciliation

Include a return-label mapping and identify every income statement that is not marked `Tax ready`.

## Investments, CGT, Trusts, And ESS

## Deductions

## Medicare, Private Health, Spouse, And Dependants

## Super, Study Loans, Fringe Benefits, And Income Tests

## FY26 Tax Calculation And Scenarios

Use the calculation-method line above only when accurate. Name any documented tool. For a prior model result with unknown tool use, write `Original calculation: model-produced. Calculator or tool use: unconfirmed.` Mark the origin itself unconfirmed only if unknown. Include the verification-required line only while unchecked. Show inputs, formulas, intermediate components, and the final reconciliation. Keep income tax, Medicare levy/reduction, MLS, private-health rebate adjustment, study/training-loan repayment, offsets/credits, PAYG withholding, and PAYG instalments separate.

Show a distinct PAYG instalments line even if confirmed zero. Use “unresolved” if unknown. Keep withholding and account balances separate. List separate HELP and MLS income calculations and the FHSS adjustment made in each, if relevant.

For a new estimate, finish with the two amounts being subtracted, then the standalone working balance line from SKILL.md. Put the net figure only on that line. Use the same line in chat and in the assessment.

## Independent Arithmetic Check

When recording an independent comparison, give both results in the comparison reply and its saved assessment. Preserve earlier comparisons in dated history only. A handover links to this paper.

- Original calculation method, tool use and source-register version, even after independent verification.
- Independent method or system, who reported the result and comparison date.
- Reconciled inputs match (confirmed / differ / unconfirmed).
- Material assumptions match (confirmed / differ / unconfirmed).
- Original and independent results with direction, difference including zero, and resolution or outstanding questions.

Ask for any missing confirmation. Keep `Unchecked model-produced working scenario` until both matches are confirmed and differences resolved. Then mark only the compared arithmetic `Independently checked`. Evidence completeness, tax treatments and any required specialist review remain separate.

## FY26 Change Validation

Confirm the HELP marginal formula, split-period PHI rates, FY26 Medicare low-income thresholds, 70c WFH rate, 88c car rate, and exclusion of later/proposed settings. Record any GIC/SIC adjustment by incurred date.

## Material Questions For Registered Tax Agent

## Factual-Consistency / Record-Hygiene Questions

## Official Sources Used

| Proposition | Official page | URL | Applicable year | Verified |
|---|---|---|---|---|

## Privacy / Redaction Status

Confirm that outputs omit TFNs, credentials, full bank identifiers, and unrelated identifiers.
```

When trust distributions are relevant, note that `B1`, `U2`, and `H1` are trustee statement-of-distribution labels supporting pre-fill and IT5, not new individual paper-return question numbers.

## Missing Information And Questions

```markdown
# FY26 Missing Information And Questions

## Taxpayer Can Act Now

Use the same short list as the checklist or link to it. Say when nothing is needed now.

## Outstanding Evidence And Facts

| Missing item | Effect on estimate or return | Owner | Status | Next step or trigger |
|---|---|---|---|---|

## Needs Registered-Tax-Agent Confirmation

| Issue | Working assumption or scenarios | Evidence supplied |
|---|---|---|

## Lower-Priority Consistency Items

| Issue | Tax-dollar impact | Suggested correction/check |
|---|---:|---|
```

## Draft review

In the private `ITR_Draft_Review.md`, identify the records compared and apply the independent arithmetic check above. Use one row per difference.

| Draft page and entry | Working entry | Source and location | Explanation | Effect if supported | Owner and next step |
|---|---|---|---|---|---|

Record the reported balances and supported reconciliation here. Keep harmless differences in the private notes. For the reply, lead with the difference between the two versions. Identify who produced each and which method or tool is known for each. A tool statement about one version must never imply the same method for the other. State whether inputs match, whether assumptions match and what still needs verification. Include the unchecked label and verification sentence in each output while applicable.

If requested, draft a separate unsent `Accountant_Questions.md`. Identify the draft and ask the accountant to explain or amend the material items against named evidence and return a revised calculation. Keep it short. Omit cosmetic changes, internal file paths, sensitive identifiers and net balances. Never imply attachments, dispatch, approval or lodgment.

## Accountant Handover

Keep the brief readable on its own. Put this information first, in order.

1. Current assessment or **No current estimate**, evidence version and date. Start the covering reply with the same status. Link to the actual current assessment using a working relative link from the brief, for example `[Current assessment](ITR_Assessment.md)` for adjacent files. If unavailable, explain the gap. Never link to a historical result as current.
2. What changed, why it matters and exactly which version has an independent arithmetic check. State what needs checking next. If no current result exists, explain the blocker and what would clear it.
3. Material questions by owner and any new, actionable taxpayer request. Put previously requested, non-blocking return details under **Later, before finalisation**, including when an old checklist still calls them next questions. Say when there is nothing new for the taxpayer. Separate pending or unavailable evidence and link to the questions paper. Keep housekeeping last.

List the real supporting filenames, distinguishing replacements from history. Include relevant source differences. Leave refund and payable figures in the assessment. Do not reproduce the comparison table, recalculate, imply a check occurred or suggest documents were sent. Keep maintainer tasks in the user reply. Match the covering reply to the brief, including when no taxpayer action is needed.

## Accountant Email Content

When the user asks for a covering email, use the same current status and materiality order for the year ended 30 June 2026. Identify only attachments actually intended by the user, by safe filename. Omit local paths, private links, TFNs, credentials and full bank identifiers.
