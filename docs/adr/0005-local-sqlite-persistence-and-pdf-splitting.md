# ADR 0005: Local SQLite Persistence & Multi-Page PDF Splitting

- **Status:** Accepted
- **Date:** 2026-12-15

## Context
Users uploading a batch of 20 invoices need their work to survive an accidental browser refresh, while still wanting an easy way to wipe sensitive client files when finished. Additionally, scanners often bundle either one multi-page invoice or multiple separate receipts into a single PDF.

## Decision
1. **Persistence:** Store uploaded files in a local `data/uploads/` directory and extraction results, edits, and saved mapping profiles in a local **SQLite** database (`data/app.db`). Provide a one-click **"Clear Session"** action to purge uploaded documents and extracted records while keeping saved mapping presets/templates.
2. **Multi-Page PDFs:** Treat a multi-page PDF as **one document by default**, and provide a **"Split PDF by Page"** option on upload/queue when a PDF is a batch scan of separate documents.

## Consequences
- **Pros:**
  - Resilient to browser refreshes and backend restarts during review.
  - Zero external database setup required (SQLite is built into Python).
  - Handles both multi-page POs and batch-scanned receipt PDFs cleanly.
- **Cons:**
  - Local disk cleanup must be managed via the Clear Session action.
