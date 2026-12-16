# 01: Single-Upload Extraction & Live Queue Tracer Bullet

**What to build:** Establish the decoupled FastAPI + React/Vite + SQLite single-user local workspace and deliver the complete end-to-end flow for a single **Upload**. A user can drop a PDF, JPG, PNG, or WebP file, submit it without authentication (using server-side `GEMINI_API_KEY`), watch **Extraction Status** advance asynchronously (`queued` → `processing` → `ready`, `failed`, or `unsupported`) via live UI polling, retry `failed` jobs, and see the persisted **Source Document** (**Invoice** including negative-amount credit memos, **Receipt**, or **Purchase Order**, with **Document Header** and zero or more **Line Items**) survive browser refreshes and backend restarts.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] User can submit a single PDF, JPG, PNG, or WebP **Upload** through the React UI and receive an immediate `queued` **Extraction Status** without blocking the HTTP request.
- [ ] An in-process SQLite-backed worker executes **Structured Extraction** via a swappable `ExtractionProvider` seam (backed by Gemini `google-genai` with a strict Pydantic response schema in production and deterministic fakes in tests).
- [ ] Extracted **Source Documents** are persisted in SQLite with canonical type (`invoice`, `receipt`, or `purchase_order`), **Document Header**, and zero or more **Line Items**; negative-amount credit memos are stored as `invoice`, and non-financial documents (e.g., packing slips, quotes) transition to `unsupported`.
- [ ] Failed extractions transition to `failed` with a visible error message and a UI/API retry action that re-queues the **Upload** to `queued`.
- [ ] Refreshing the browser restores all **Uploads**, **Extraction Status** values, and extracted **Source Documents** from local SQLite and local upload storage.
- [ ] Automated backend API tests (against real SQLite and a fake `ExtractionProvider`) and frontend React integration tests verify the full ingest, polling, retry, and persistence flow.
