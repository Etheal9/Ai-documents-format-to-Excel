# 0003: Deterministic Math Audit, Separated Review Status, and Mixed-Currency Export

Raw AI extraction can misread digits, so we run a deterministic **Math Audit** (`passed`, `warning`, `mismatch`) immediately after **Structured Extraction** and after any manual edit, surfaced in a side-by-side **Document Review** workspace.

We separate **Audit Status** from human **Review Status** (`pending`, `approved`, `excluded`) and gate Excel export strictly on `approved`: this ensures a vendor's own printed arithmetic error never traps an accountant from exporting a valid **Source Document**, while unverified `mismatch` items never leak into an **Exported Workbook**. Mixed-currency batches export into the same **Exported Workbook** with an explicit per-row currency value and without currency conversion or cross-currency summary totals.

## Considered Options
- **Gating export directly on Audit Status (`passed`)**: Would block valid supplier bills that have rounding quirks or vendor-side typos.
- **Allowing unreviewed `pending` exports or splitting mixed currencies across files**: Risks silent ledger errors and breaks single-workbook accounting imports.
