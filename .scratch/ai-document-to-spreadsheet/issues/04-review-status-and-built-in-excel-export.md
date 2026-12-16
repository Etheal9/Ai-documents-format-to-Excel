# 04: Independent Review Status, Batch Approval & Built-In Excel Export

**What to build:** Separate human **Review Status** (`pending`, `approved`, `excluded`) from machine **Audit Status** so a user can approve a valid **Source Document** even if the supplier's printed bill has a math `mismatch` (or exclude unwanted/duplicate items), add a one-click *"Approve all passed"* action, seed the four built-in **Mapping Profiles** (*Standard Two-Sheet*, *Flat Line-Item Table*, *QuickBooks Import*, *Xero Import*), and generate downloadable **Exported Workbooks** containing strictly `approved` **Source Documents** with original per-row currencies preserved.

**Blocked by:** 03: Deterministic Math Audit & Side-by-Side Document Review

**Status:** ready-for-agent

- [ ] Every **Source Document** tracks **Review Status** (`pending` by default, switchable to `approved` or `excluded` via API and **Document Review** UI) independently of its **Audit Status**—allowing `mismatch` or `warning` documents to be explicitly `approved`.
- [ ] Clicking *"Approve all passed"* transitions all currently `pending` **Source Documents** whose **Audit Status** is `passed` to `approved` in one action, leaving `warning`, `mismatch`, and `excluded` items untouched.
- [ ] Four immutable built-in **Mapping Profiles** (*Standard Two-Sheet*, *Flat Line-Item Table*, *QuickBooks Import*, *Xero Import*) are seeded in SQLite and selectable in the export UI.
- [ ] Triggering export generates and downloads an `.xlsx` **Exported Workbook** via `openpyxl` containing strictly `Review Status == approved` **Source Documents** (omitting `pending` and `excluded` items, and returning a clear validation error if zero documents are `approved`).
- [ ] Mixed-currency batches (e.g., `USD` and `EUR`) export into the same **Exported Workbook** with an explicit per-row currency column, plain numeric values without hardcoded `$` symbols, and no cross-currency sum formulas across differing currencies.
- [ ] Backend HTTP tests re-open generated **Exported Workbooks** with `openpyxl` to assert sheet layouts, export gating, and mixed-currency rules; frontend tests verify approval flows and download triggers.
