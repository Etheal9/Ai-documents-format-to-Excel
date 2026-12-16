# ADR 0004: Custom Excel Column Mapping, Presets & Template Ingestion

- **Status:** Accepted
- **Date:** 2026-12-15

## Context
Different customers export into completely different spreadsheets: accountants import into QuickBooks or Xero, distributors need flat SKU/PO line tables, and offices often have an existing `.xlsx` workbook with fixed column headers.

## Decision
Support three complementary mapping modes powered by `openpyxl`:
1. **Built-in Presets:** Standard Two-Sheet (`Summary` + `Line Items`), Flat Line-Item Table, QuickBooks-style, and Xero-style.
2. **Visual Column Builder:** Users can add, rename, reorder, and map columns to any extracted header/line-item field or static value, and choose row granularity (document vs. line-item).
3. **`.xlsx` Template Upload:** Users can upload an existing `.xlsx` file; the backend parses its header row and auto-maps extracted fields to matching column names, allowing manual adjustment before export.

Custom mappings and uploaded templates are **saved locally** for reuse across sessions.

## Consequences
- **Pros:**
  - Directly fits existing accounting/ERP import workflows without manual copy-pasting in Excel after download.
- **Cons:**
  - Requires a mapping schema & persistence layer, plus careful handling of Excel data types (dates, decimals, currencies) in `openpyxl`.
