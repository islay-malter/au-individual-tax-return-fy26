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

`Status` is one of `Obtain`, `Confirm/reconcile`, `If obtainable`, `If useful`, `If threshold met`, or `Check`. Omit `Review Gates` when nothing has triggered one. Keep the question batch bounded, since the generator caps it at eight and states how many remain, rather than emitting the full outstanding list at once.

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
Independent check: Not performed / Method, reviewer or system and comparison date
Calculation method: model-produced; no deterministic calculator was used.
Independent verification required: recompute independently, compare with myTax, or have a registered tax agent review before relying on this result.

This is a working preparation and review document, not tax advice.

## Executive Summary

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

Unless a separate deterministic tool is explicitly used and named, include the exact calculation-method and independent-verification statements above. Show inputs, formulas, intermediate components, and the final reconciliation. Keep income tax, Medicare levy/reduction, MLS, private-health rebate adjustment, study/training-loan repayment, offsets/credits, PAYG withholding, and PAYG instalments separate.

Show a distinct PAYG instalments line even if confirmed zero. Use “unresolved” if unknown. Keep withholding and account balances separate. List separate HELP and MLS income calculations and the FHSS adjustment made in each, if relevant.

## Independent Arithmetic Check

Record the independent method, myTax comparison, or registered-tax-agent review; its date; material differences; and their resolution. Until this exists, keep the arithmetic status `Unchecked model-produced working scenario`.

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

## Blocks A Reliable Estimate

| Missing item | Why it matters | Owner / next action |
|---|---|---|

## Needs Registered-Tax-Agent Confirmation

| Issue | Working assumption or scenarios | Evidence supplied |
|---|---|---|

## Lower-Priority Consistency Items

| Issue | Tax-dollar impact | Suggested correction/check |
|---|---:|---|
```

## Accountant Email Content

When the user asks for an email, state that the return is for the year ended 30 June 2026, list the attached evidence, and group questions by materiality. Do not include TFNs, credentials, or full bank identifiers in the email draft.
