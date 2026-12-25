# FY26 Assessment And Reconciliation

Use this after intake and evidence collection. The goal is an auditable working assessment, not a substitute for professional advice.

## Classify The Evidence

Tag each source as one of:

- `official-prefill`: ATO or tax-agent pre-filling report/data.
- `mytax-prefilled`: values displayed as pre-filled inside myTax.
- `mytax-draft`: saved return/customer-copy output that may include user-entered or carried-forward tool data.
- `issuer-document`: employer, bank, registry, fund, insurer, broker, platform, charity, or other issuer evidence.
- `transaction-record`: contract note, invoice, receipt, CSV, statement, or contemporaneous log.
- `taxpayer-fact`: a fact confirmed by the taxpayer but not yet documented.
- `calculation`: a derived amount with formula and input sources.

A document that says it cannot be used to lodge a return but displays return labels or taxable income is normally a saved myTax draft/customer copy unless clearly identified as a pre-filling report.

## Source Register Minimum Fields

For every amount used, capture:

- area and return label/use;
- source file or user-confirmed fact;
- page, section, row, or transaction reference where available;
- gross amount, withholding/credit, ownership split, and currency/FX basis as relevant;
- evidence class and confidence;
- reconciliation status and unresolved questions
- retention reason and next review date for each record. Keep ordinary deduction evidence generally for five years from lodgment. Keep asset, improvement and cost-base history through ownership and the applicable CGT record period. For crypto, allow five years from the latest of preparation or receipt, completion of the transaction or act, and the CGT event year. Preserve supporting material through the applicable amendment period. For carried losses establish the statutory minimum for the record first. As a separate prudential safeguard under TD 2007/2 keep it until the later of that minimum and the end of the assessment review period for the year when the loss is fully deducted or applied. An unused loss keeps this second date open. Check disputes, rental capital works and special rules before disposal. Never delete records automatically.

Never copy TFNs, credentials, account identifiers, or unrelated identifiers into the register.

## Reconciliation Rules

- Reconcile issuer documents and transaction records against pre-fill; investigate differences rather than choosing one silently.
- Pre-fill is evidence, not proof that an item is complete, correct, or deductible.
- A pre-filled depreciation/capital-allowance amount may be saved tool data. Obtain the underlying asset and substantiation before including it.
- Reconcile joint accounts and holdings to legal/economic ownership rather than defaulting to an even split without evidence.
- Reconcile AMIT cost-base adjustments, DRP acquisitions, corporate actions, brokerage, FX, and carried-forward losses before relying on a CGT summary.
- Reconcile ESS income and later CGT separately; a platform sale total does not establish the correct ESS taxing point or CGT cost base.
- Reconcile trust distributions to the issuer annual statement even when FY26 trust detail is pre-filled.
- Classify each gift or contribution first. Apply ordinary DGR rules to ordinary gifts, and apply the separate political-contribution, property-gift, or material-benefit contribution rules when those facts are present.
- Track PAYG withholding and PAYG instalments separately. The ATO credits instalments in the assessment. Do not enter them as withholding or as a separate tax return claim. Reconcile notices, variations and the account. Show a separate instalments line, including confirmed nil, in the working papers. Keep outstanding debts and payments separate.
- Trace trust entitlement at 30 June even if unpaid. Use the issuer's distribution statement even when pre-fill is missing. Map the investment components below into the IT5 net financial investment loss calculation with their related allowable expenses. They are breakdowns of existing income. Do not add them again. Request the full statement and any corrections if the splits do not reconcile.
  - B1 is the non-primary production managed investment scheme component. Reconcile it to the trust share at Q13 U with its exclusions.
  - U2 is the investment-related franked distribution component. Reconcile it to Q13 C, including the relevant gross-up. Check the franking credit separately.
  - H1 is the investment-related other assessable foreign income component. Reconcile the foreign income at Q20 and check Q19 if attribution applies. Check foreign tax separately. Do not copy issuer labels into unrelated fields.
- For every capital-account AMIT holding, reconcile the AMMA attributed gains separately from cost-base adjustments. A net reduction floors the cost base at zero. The excess gives a distinct CGT event E10 gain. Include the relevant gross gains once in total current-year gains before losses and concessions. Show how eligible losses and discounts lead to the net capital gain and record unused losses separately. Always apply the schedule checks below, including where the net result is nil.
- For myTax check the CGT schedule even without a disposal. Total current-year gains or total losses over $10,000, including relevant distributed gains, code W or a qualifying earn-out amendment can trigger it. Paper Q18 H, A and V cover total gains, net gain and losses carried forward respectively. For Q20 P check aggregate direct and indirect offshore interests of A$50,000 or more at any time. Record valuation and FX evidence.
- For deferred ESS distinguish rights and shares. Ask explicitly when any real risk of forfeiture ceased. A date for lifting disposal restrictions alone cannot establish that fact. Check exercise, plan terms and any earlier taxing point. Cessation alone no longer triggers a new point from 1 July 2022. Test disposal within 30 days of a provisional taxing point, including across 30 June. Obtain the original ESS statement and request the amended ESS statement and employer reporting confirmation where a disposal changes the taxing point or discount. Reconcile both years, pre-fill and any return amendment before recognising another gain. Refer legacy, start-up and cross-border cases.
- For holiday homes review use, purpose, peak periods, availability and apportionment under TR 2026/1 and PCG 2026/2. PCG 2026/3 paragraphs 11–13 describe limited compliance treatment of section 26-50 for relevant expenses incurred before 1 July 2026. Test entitlement independently. The approach grants no deduction for private costs. Check TR 2026/1 Appendix 2 exceptions for avoidance, fraud, evasion or inappropriate advantage.

## Calculation Gates

A failed material source check blocks calculation, even with a complete file and a current snapshot. Give a checklist of outstanding checks and withhold any estimate in chat and files.

Before calculating, confirm:

- The package is within its `reverify-by` date, or its material official sources have been revalidated and the package metadata updated.
- `2025-26` income year and relevant residency basis.
- Official sources and access date for every material rate, threshold, label, and record rule.
- Income for Medicare levy surcharge/private-health purposes, spouse/family status, dependants, and cover days.
- Study/training-loan repayment income and the FY26 marginal repayment formula.
- Whether Division 293 income plus low-tax contributions is near or above the $250,000 threshold, even when no determination has been received.
- Taxable income, offsets, credits, Medicare treatment, and PAYG amounts all reconcile to sources.

For part-year/foreign/temporary residency, foreign tax, deceased estates, ESS with cross-border service, complex trusts, crypto reconstruction, rental/business/PSI schedules, and unusual CGT events, prepare evidence and scenarios but require registered-tax-agent confirmation before presenting a single treatment as settled.

## Working Calculation Order

This is a documentation and reconciliation sequence, not a deterministic calculator. Unless a separate deterministic tool is explicitly used and named, label the result `Unchecked model-produced working scenario` and state `Calculation method: model-produced; no deterministic calculator was used.` Until an independent check exists, also state `Independent verification required: recompute independently, compare with myTax, or have a registered tax agent review before relying on this result.`

1. Reconcile assessable income by label/category.
2. Reconcile deductions and identify substantiation gaps.
3. Calculate taxable income under the supported residency assumptions.
4. Apply FY26 income-tax rates and offsets.
5. Apply Medicare levy, any reduction/exemption, MLS, and private-health rebate adjustment.
6. Apply FY26 study/training-loan compulsory repayment where relevant.
7. Apply refundable/non-refundable credits, PAYG withholding, and PAYG instalments.
8. Present payable/refund scenarios and sensitivity to unresolved items.

Show every input, formula, intermediate component, and final reconciliation. Do not silently net items that appear separately on an assessment. Keep tax, Medicare, study-loan repayment, credits, withholding, and instalments visible.

## Liabilities Assessed Outside The Notice Of Assessment

Some amounts are real liabilities for the year but are assessed separately, so a working estimate that reconciles perfectly to the ordinary notice of assessment can still understate what the taxpayer ends up paying. Flag these rather than folding them into the refund or payable figure.

Division 293 is the common one. Where Division 293 income plus low-tax (concessional) contributions approaches or exceeds the `$250,000` threshold in `references/fy26-rates-and-thresholds.md`:

- Say so explicitly in the assessment, even when no determination has been issued. The determination ordinarily follows fund reporting and can arrive well after the return is lodged.
- Estimate it separately from the income-tax reconciliation, and never net it against the refund or payable amount.
- Use the contribution figures from the fund or the ATO account rather than inferring them from reportable employer super on an income statement, which is a different measure.
- Treat the threshold as an alert, not a conclusion. Division 293 income has its own definition, and the tax applies to the lesser of the low-tax contributions and the excess over the threshold.

Reconcile any excess contributions determination against the latest assessment. Excess concessional contributions can increase assessable income and trigger an offset. Associated earnings on released excess non-concessional contributions can affect the return too. Check amended assessments and avoid duplicate entries. Loan-account adjustments remain separate from compulsory repayments.

## Final Review

- Every amount maps to a source or labelled assumption.
- Every material discrepancy has an explanation or question.
- Proposals and later-year changes are excluded.
- The result states whether it is preliminary, source-reconciled, or ready for agent review.
- The arithmetic status is `Unchecked model-produced working scenario` or names the independent check and records its reconciliation.
- An unchecked estimate includes the exact calculation-method and independent-verification statements required above.
- Material tax-dollar issues are separate from zero-dollar or factual-consistency issues.
