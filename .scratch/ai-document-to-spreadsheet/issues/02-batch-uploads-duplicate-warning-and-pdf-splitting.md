# 02: Batch Uploads, Duplicate File Warning & Binary PDF Splitting

**What to build:** Expand ingestion so a user can drag and drop a batch of multiple PDF and image **Uploads** at once, receive an immediate duplicate warning if an **Upload** matches the content hash of an existing file in the workspace, and optionally toggle *"Split PDF by Page"* per multi-page PDF **Upload** so each page spawns its own independent **Source Document** before **Structured Extraction** runs (while keeping multi-page PDFs grouped as one **Source Document** by default).

**Blocked by:** 01: Single-Upload Extraction & Live Queue Tracer Bullet

**Status:** ready-for-agent

- [ ] User can select or drag-and-drop multiple PDF, JPG, PNG, and WebP **Uploads** in a single batch and queue all of them asynchronously with per-item **Extraction Status** tracking.
- [ ] Uploading a file whose content hash matches an existing **Upload** in the current workspace surfaces a clear duplicate warning in the API response and UI instead of silently creating duplicate work.
- [ ] Multi-page PDF **Uploads** default to *"Split PDF by Page"* disabled and produce one **Source Document** covering all pages.
- [ ] Enabling *"Split PDF by Page"* on a multi-page PDF **Upload** splits the PDF into single-page artifacts using `pypdf` and queues one independent **Source Document** per page for **Structured Extraction**.
- [ ] Backend HTTP tests (with real multi-page PDFs via `pypdf` and fake `ExtractionProvider`) and frontend integration tests verify batch submission, duplicate-hash warning, and default vs split-page behavior.
