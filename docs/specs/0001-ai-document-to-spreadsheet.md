# Specification: AI Document-to-Spreadsheet Platform

## Problem Statement

Accountants, distributors, and office operations teams receive high volumes of commercial **Invoices**, point-of-sale **Receipts**, and **Purchase Orders** as PDFs and smartphone photos with inconsistent layouts, multi-page tables, and varying currencies. Manually re-keying **Document Header** details and **Line Items** into accounting or inventory spreadsheets is slow, error-prone, and brittle—especially when a single misread digit corrupts downstream ledgers or when rigid OCR templates break on new suppliers. Even when data is extracted, teams still have to copy-paste it into company-specific Excel layouts, QuickBooks/Xero import formats, or pre-formatted company workbooks.

## Solution

A single-user local web application that turns batches of PDF and image **Uploads** into verified, export-ready **Exported Workbooks** formatted to the user's exact Excel structure.

### Who Uses It
- **Accountants & Bookkeepers:** Reconcile supplier **Invoices** and **Receipts**, catch arithmetic errors before posting, and export clean batches into QuickBooks, Xero, or custom monthly AP **Spreadsheet Templates**.
- **Distributors & Procurement Teams:** Extract itemized **Purchase Orders** and supplier **Invoices** (including SKUs, quantities, units, and unit prices) into flat line-item tables for inventory and ERP import.
- **Office Operations Staff:** Convert mixed batches of bills and **Receipts** into standardized Excel summaries without setting up per-vendor rules.

### Features & Functionality
- **Batch Upload & Binary PDF Splitting:** Drag-and-drop PDF, JPG, PNG, or WebP **Uploads**; multi-page PDFs default to a single **Source Document**, with a per-**Upload** toggle to split one page into one **Source Document**.
- **Duplicate Detection:** Warns on exact-content duplicate **Uploads** at ingest and flags matching supplier + document number pairs as potential duplicates during **Document Review**.
- **Async Background Structured Extraction:** Queues **Uploads** in a local SQLite-backed worker pool and streams live **Extraction Status** progress (`queued`, `processing`, `ready`, `failed`, `unsupported`) to the UI while extracting typed **Document Header** and **Line Item** data via Gemini Vision.
- **Deterministic Math Audit:** Verifies line math, subtotal sums, and grand total arithmetic immediately after extraction and after every user edit, computing **Audit Status** (`passed`, `warning`, `mismatch`) without overwriting extracted values.
- **Side-by-Side Document Review:** Displays the zoomable multi-page PDF or image on the left next to editable **Document Header** fields, an inline-editable **Line Item** grid, audit badges, and **Review Status** controls (`pending`, `approved`, `excluded`), plus an *"Approve all passed"* batch shortcut.
- **Mapping Profiles & Template-Preserving Export:** Supports built-in **Mapping Profiles** (Standard Two-Sheet, Flat Line-Item Table, QuickBooks Import, Xero Import), a visual column builder (reorder, rename, **Row Granularity**, **Static Values**), and `.xlsx` **Spreadsheet Template** ingestion that preserves the original workbook's sheets, title blocks, styling, and formulas while appending rows below an auto-detected (and manually overridable) header row.
- **Mixed-Currency Export & Session Persistence:** Exports only `approved` **Source Documents** into a single **Exported Workbook** preserving original currencies per row, persists work across browser refreshes in SQLite, and provides a one-click *"Clear Session"* action to purge workspace **Uploads** and **Source Documents** while retaining saved **Mapping Profiles** and **Spreadsheet Templates**.

### Core User Journeys
1. **Clean Batch Ingest to Export:** User drops 20 **Uploads** → chooses whole-file or split-by-page → watches **Extraction Status** move from `queued` to `ready` → sees 18 `passed` and 2 `mismatch` **Audit Status** results → clicks *"Approve all passed"* → inspects the 2 flagged items side by side, fixes a misread quantity, approves them → selects a **Mapping Profile** → downloads the **Exported Workbook**.
2. **Vendor-Side Math Error Override:** User inspects a `mismatch` **Source Document**, verifies against the original scan that the supplier's printed paper **Invoice** itself has a 2-cent arithmetic error, leaves the printed total intact (or adjusts as needed), and explicitly sets **Review Status** to `approved` so the document exports.
3. **Summary-Only Receipt Processing:** User uploads thermal **Receipts** with no itemized table → extraction produces a **Document Header** with zero **Line Items** → **Math Audit** validates header totals → user approves and exports using a document-level **Row Granularity** **Mapping Profile**.
4. **Custom Spreadsheet Template Setup & Reuse:** User uploads an existing company `.xlsx` **Spreadsheet Template** with a logo block in rows 1–3 and headers on row 4 → confirms the auto-detected sheet and header row (or overrides them) → maps columns to extracted fields and **Static Values** → saves the **Mapping Profile** → exports approved **Source Documents** into a styled copy of that template and reuses the saved profile in future sessions.
5. **Unsupported or Duplicate Cleanup:** User submits a packing slip or duplicate **Upload** → system marks the packing slip `unsupported` (or flags a matching supplier + document number pair) → user marks unwanted items `excluded` so they stay out of the **Exported Workbook** → finishes session and clicks *"Clear Session"* to wipe client files while keeping saved **Mapping Profiles**.

## User Stories

1. As an accountant, I want to drag and drop multiple PDF, JPG, PNG, and WebP **Uploads** at once, so that I can process a whole folder of supplier bills in one batch.
2. As an office operations user, I want multi-page PDF **Uploads** to stay grouped as one **Source Document** by default, so that a 3-page **Invoice** is not fragmented across separate records.
3. As an accountant, I want a per-**Upload** *"Split PDF by Page"* option when submitting a batch scan PDF, so that each page becomes its own **Source Document** automatically.
4. As a user, I want to be warned immediately if I submit an **Upload** whose file content is identical to one already in the workspace, so that I do not waste time or API calls re-extracting the exact same file.
5. As an accountant, I want **Structured Extraction** to run asynchronously in the background with live **Extraction Status** updates, so that large batches never time out my browser and I can start reviewing early items while others finish.
6. As a user, I want **Uploads** that cannot be processed due to API or file errors to show `failed` **Extraction Status** with a retry action, so that transient failures do not lose my place in the batch.
7. As a user, I want non-financial documents (such as packing slips or quotes) to be classified as `unsupported` rather than coerced into fake **Invoices**, so that non-accounting paperwork does not corrupt my batch.
8. As an accountant, I want credit memos to be extracted as **Invoices** with negative amounts, so that credits flow cleanly into the same ledger workflow without extra document types.
9. As a distributor, I want **Structured Extraction** to capture **Document Header** fields (document type, supplier name, supplier tax ID, document number, issue date, due date, currency, payment terms, subtotal, tax total, shipping, discount, grand total), so that all header metadata is ready for export.
10. As a distributor, I want **Structured Extraction** to capture every **Line Item** (SKU, description, quantity, unit, unit price, tax amount, line total), so that itemized inventory and purchase details are preserved.
11. As an office operations user, I want summary-only **Receipts** and simple **Invoices** with zero **Line Items** to be accepted as valid **Source Documents**, so that I am not blocked when a receipt has no itemized table.
12. As an accountant, I want an automated **Math Audit** to run immediately after extraction and after any manual edit, so that I can trust numeric accuracy without hand-calculating every row.
13. As an accountant, I want **Audit Status** to distinguish `passed`, `warning` (minor rounding or missing optional breakdown fields), and `mismatch` (totals disagree beyond tolerance), so that my attention goes straight to real discrepancies.
14. As an accountant, I want **Document Review** to display the original **Upload** (zoomable and multi-page navigable) side by side with editable **Document Header** fields and an inline-editable **Line Item** grid, so that I can visually verify any flagged figure against the scan.
15. As an accountant, I want the **Document Review** workspace to highlight the exact **Line Item** or header total failing the **Math Audit**, so that I can spot an AI misread digit in seconds.
16. As an accountant, I want **Review Status** (`pending`, `approved`, `excluded`) to be independent of **Audit Status**, so that I can approve a valid **Source Document** even when the supplier's printed paper invoice has a minor arithmetic error.
17. As an accountant, I want a one-click *"Approve all passed"* action, so that batches with clean math do not require approving every **Source Document** individually.
18. As an accountant, I want potential duplicate **Source Documents** (matching supplier + document number) flagged in **Document Review**, so that I can inspect both and mark one `excluded`.
19. As a user, I want only `approved` **Source Documents** included when generating an **Exported Workbook**, so that unreviewed `pending` items or `excluded` duplicates never slip into accounting.
20. As an accountant, I want built-in **Mapping Profiles** (Standard Two-Sheet, Flat Line-Item Table, QuickBooks Import, Xero Import) available out of the box, so that I can export immediately without building columns from scratch.
21. As a distributor, I want a visual **Mapping Profile** builder where I can add, remove, rename, and reorder columns, choose **Row Granularity** (one row per **Source Document** vs one row per **Line Item**), and add **Static Values**, so that exports match our internal ERP format.
22. As an accountant, I want to upload an existing `.xlsx` **Spreadsheet Template**, have the system auto-detect the target sheet and header row (and let me override either), and auto-map matching columns, so that I can export directly into my company's existing workbook format.
23. As an accountant, I want exporting with a **Spreadsheet Template** to populate a copy of the original `.xlsx` file below its header row—preserving title blocks, styling, formulas, and additional tabs—so that I do not have to re-format the **Exported Workbook** in Excel.
24. As a bookkeeper working with international suppliers, I want mixed-currency batches (e.g., `USD` and `EUR`) to export into the same **Exported Workbook** with an explicit currency column per row and no cross-currency sum formulas or hardcoded currency symbols, so that values stay accurate in their original currencies.
25. As a user, I want saved **Mapping Profiles** and **Spreadsheet Templates** to persist locally across sessions and browser refreshes, so that I only configure each export format once.
26. As an accountant handling confidential client files, I want a one-click *"Clear Session"* button that deletes all **Uploads** and **Source Documents** from local storage and SQLite while keeping my saved **Mapping Profiles**, so that client data is cleaned up safely when finished.

## Implementation Decisions

- **Architecture & Local Boundary:** Decoupled two-tier local web application (Python FastAPI backend + React/TypeScript/Vite/Tailwind frontend) with local file storage and SQLite persistence. Single-user local workspace with no authentication, no multi-tenant isolation, and `GEMINI_API_KEY` read from server-side configuration.
- **Canonical Document Types & Structure:** V1 recognizes **Invoice** (including credit memos represented with negative amounts), **Receipt**, and **Purchase Order**. Each **Source Document** has one **Document Header** and zero or more **Line Items**. Non-financial documents (e.g., packing slips, quotes) are recorded with **Extraction Status** `unsupported`.
- **Upload Ingestion & PDF Splitting:** Accepted formats are PDF, JPG, PNG, and WebP. Duplicate file detection compares a content hash of the **Upload** at ingest and returns a duplicate warning without silently dropping user intent. Multi-page PDFs create one **Source Document** by default; enabling *"Split PDF by Page"* creates one **Source Document** per PDF page before extraction.
- **Async Background Extraction Queue:** **Structured Extraction** calls Gemini (`google-genai`) with native file parts and a strict Pydantic JSON response schema. Extraction runs asynchronously in an in-process worker pool backed by SQLite so large batches never block HTTP requests or require external brokers (Redis/Celery). Frontend polls batch status until terminal states (`ready`, `failed`, `unsupported`).

```text
Upload / Source Document Extraction Status:
  queued ──▶ processing ──▶ ready
                     ├──▶ failed       (retryable)
                     └──▶ unsupported  (non-financial document)

Review Status (independent of Audit Status):
  pending ◀──▶ approved   (included in Exported Workbook)
     └────────▶ excluded   (retained for audit trail, omitted from export)
```

- **Deterministic Math Audit & Business Rules:** Runs in Python immediately after **Structured Extraction** and synchronously whenever a user edits **Document Header** or **Line Item** fields in **Document Review**:
  - *Line check:* `quantity * unit_price` compared to `line_total` within rounding tolerance (`0.02`).
  - *Subtotal check:* `sum(line_items.line_total)` compared to `subtotal` when **Line Items** and `subtotal` are present.
  - *Grand total check:* `subtotal + tax_total + shipping - discount` compared to `grand_total`.
  - **Audit Status** rules: `mismatch` when any computable check exceeds tolerance; `warning` when minor rounding occurs within warning band or optional intermediate fields (e.g., `subtotal` or `unit_price`) are absent on a summary document; `passed` when all applicable checks reconcile cleanly.
- **Duplicate Source Document Flagging:** After extraction (and on supplier/number edits), the backend checks active **Source Documents** in the session for matching normalized supplier name + document number pairs and surfaces a duplicate warning flag in **Document Review**.
- **Mapping Profiles, Template Preservation, & Export Rules:**
  - Built-in **Mapping Profiles** (Standard Two-Sheet, Flat Line-Item Table, QuickBooks Import, Xero Import) ship seeded and immutable (clonable for customization).
  - Custom **Mapping Profiles** define sheets, **Row Granularity** (`document` vs `line_item`), column ordering, column headers, mapped **Document Header** / **Line Item** fields, and **Static Values**.
  - Uploading a `.xlsx` **Spreadsheet Template** stores the original workbook file, auto-detects the most likely target sheet and header row index (allowing user override in UI), and auto-maps matching headers. On export, `openpyxl` loads a copy of the stored template workbook and writes rows starting immediately below the configured header row, preserving existing sheets, styling, title rows, and formulas.
  - **Export Gating & Multi-Currency Rule:** Export endpoints filter strictly to `Review Status == approved`. Mixed-currency batches write into the same **Exported Workbook** with an explicit `currency` column per row, plain numeric formatting (never hardcoding `$`), and no cross-currency sum formulas across differing currencies.
- **Session Cleanup:** *"Clear Session"* atomically deletes uploaded files, split page artifacts, and **Source Document** / **Line Item** records in SQLite while preserving saved **Mapping Profiles** and **Spreadsheet Templates**.

## Testing Decisions

- **Testing Philosophy:** Test exclusively through external behavior—never assert on internal helper calls, private functions, or mocked SQLite queries. Let real SQLite, real `pypdf` PDF splitting, and real `openpyxl` workbook generation/parsing run in tests so generated `.xlsx` files and persisted state are verified end-to-end.
- **Backend Test Seam (Primary):** Exercise all workflows through FastAPI HTTP endpoints (`TestClient` / `httpx`) against a temporary SQLite database and temporary upload directory, swapping only the Gemini network call behind a single `ExtractionProvider` interface that returns deterministic structured payloads (or simulated errors/unsupported responses). Re-open every generated **Exported Workbook** with `openpyxl` to assert sheet names, header row positions, preserved template styling/title rows, mapped values, **Static Values**, currency handling, and exclusion of non-`approved` records.
- **Frontend Test Seam:** Test React user flows with Vitest + React Testing Library against mocked HTTP responses (MSW or fetch mock) covering **Upload** submission + split toggle, live polling of **Extraction Status**, side-by-side **Document Review** editing + audit badge updates, *"Approve all passed"*, **Mapping Profile** / **Spreadsheet Template** sheet & header-row selection, export download trigger, and *"Clear Session"*.
- **Prior Art:** Greenfield repository (no existing test suite); establish these two high-level integration suites as the sole test patterns before adding module-level unit tests.

## Out of Scope

- Multi-user accounts, authentication, role-based access control, or multi-tenant workspace isolation.
- Browser-supplied Gemini API keys (`GEMINI_API_KEY` is configured server-side only).
- Automatic currency conversion or FX rate lookups during extraction or export.
- Custom page-range grouping or AI automatic document-boundary detection inside mixed multi-page PDFs (v1 splitting is binary per **Upload**: whole file vs 1 page = 1 **Source Document**).
- Direct OAuth API push integrations into QuickBooks Online, Xero, or ERPs (v1 exports `.xlsx` **Exported Workbooks** formatted for import).
- Supporting document classes beyond **Invoice** (including negative-amount credit memos), **Receipt**, and **Purchase Order**.

## Further Notes

### Acceptance Criteria
1. **Batch Upload & Splitting:** Uploading 5+ mixed PDF/image files persists them locally; enabling *"Split PDF by Page"* on a 3-page PDF creates 3 distinct **Source Documents**, whereas leaving it off creates 1 **Source Document**. Submitting an identical file triggers a duplicate-upload warning.
2. **Async Queue & Lifecycle:** Submitting a batch returns immediately with `queued` **Extraction Status**, background workers advance items through `processing` to `ready` (or `failed` / `unsupported`), and refreshing the browser preserves all queued/completed state from SQLite.
3. **Math Audit & Review Independence:** Editing a **Line Item** quantity in **Document Review** recalculates **Audit Status** immediately; a `mismatch` **Source Document** can still be marked `approved` by the user and successfully exported.
4. **Export Gating & Mixed Currencies:** Exporting a batch containing `approved`, `pending`, and `excluded` **Source Documents** includes only `approved` items; a batch mixing `USD` and `EUR` writes both into the **Exported Workbook** with accurate per-row currency values and no cross-currency sum totals or hardcoded `$` symbols.
5. **Template Preservation:** Importing an `.xlsx` **Spreadsheet Template** with title rows above row 4 and custom styling produces an **Exported Workbook** retaining rows 1–3, extra tabs, and styling while appending mapped rows starting at row 5.
6. **Clear Session:** Triggering *"Clear Session"* removes all **Uploads** and **Source Documents** from disk and SQLite while all saved **Mapping Profiles** and **Spreadsheet Templates** remain intact and usable.
