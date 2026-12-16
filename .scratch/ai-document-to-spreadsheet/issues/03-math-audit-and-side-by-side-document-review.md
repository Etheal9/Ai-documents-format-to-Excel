# 03: Deterministic Math Audit & Side-by-Side Document Review

**What to build:** Add deterministic **Math Audit** checks (`Audit Status`: `passed`, `warning`, `mismatch`) immediately after **Structured Extraction** and on every manual edit, flag matching supplier + document number pairs as potential duplicate **Source Documents**, and deliver the side-by-side **Document Review** workspace where a user inspects the zoomable multi-page PDF/image **Upload** next to editable **Document Header** fields, an inline-editable **Line Item** grid, and highlighted arithmetic discrepancies.

**Blocked by:** 01: Single-Upload Extraction & Live Queue Tracer Bullet

**Status:** ready-for-agent

- [ ] Deterministic **Math Audit** runs in Python after extraction and after every **Document Header** or **Line Item** edit, checking line math (`quantity * unit_price ≈ line_total` within `0.02`), subtotal sum (`sum(line_items.line_total) ≈ subtotal` when both exist), and grand total (`subtotal + tax_total + shipping - discount ≈ grand_total`).
- [ ] **Audit Status** assigns `mismatch` when any computable check exceeds tolerance, `warning` for minor rounding within the warning band or missing optional breakdown fields on summary-only documents, and `passed` when all applicable checks reconcile cleanly.
- [ ] **Document Review** renders the original PDF/image (with zoom and multi-page navigation) side by side with editable **Document Header** fields, an inline-editable **Line Item** table (supporting add, edit, and delete of rows down to zero **Line Items**), and visual highlights on the specific mismatched rows or totals.
- [ ] Saving edits persists updated fields in SQLite and immediately returns and displays the recalculated **Audit Status**.
- [ ] Active **Source Documents** sharing a normalized supplier name + document number display a potential-duplicate warning badge in **Document Review** without automatically deleting either record.
- [ ] Backend HTTP tests and frontend React integration tests cover `passed`/`warning`/`mismatch` transitions, live edit recalculation, zero-line-item receipts, and duplicate supplier+number flagging.
