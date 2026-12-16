# 07: One-Click Clear Session Cleanup

**What to build:** Deliver the one-click *"Clear Session"* workflow (with an explicit confirmation prompt) so an operator finishing a confidential client batch can atomically purge all **Uploads**, split page artifacts, and **Source Document** / **Line Item** records from local disk and SQLite while keeping all saved custom **Mapping Profiles** and **Spreadsheet Templates** intact for future sessions.

**Blocked by:** 06: Template-Preserving Spreadsheet Template Ingestion & Export

**Status:** ready-for-agent

- [ ] Clicking *"Clear Session"* in the UI opens a confirmation step explaining that active **Uploads** and **Source Documents** will be permanently deleted while saved **Mapping Profiles** and **Spreadsheet Templates** will be kept.
- [ ] Confirming *"Clear Session"* atomically removes all **Upload** files, split PDF page artifacts, and **Source Document** / **Line Item** rows from SQLite and local disk storage.
- [ ] Built-in **Mapping Profiles**, user-created custom **Mapping Profiles**, and uploaded `.xlsx` **Spreadsheet Templates** (both database metadata and stored template files) remain completely intact and immediately usable for a new batch after cleanup.
- [ ] If any background **Structured Extraction** jobs are in `queued` or `processing` state when *"Clear Session"* is triggered, they are safely cancelled/drained so stale records cannot be written back after cleanup.
- [ ] Backend HTTP tests (verifying disk files, SQLite rows, and surviving template-backed exports) and frontend integration tests verify the complete cleanup and post-clear workflow.
