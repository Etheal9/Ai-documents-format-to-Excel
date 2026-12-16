# 05: Visual Mapping Profile Builder & Static Values

**What to build:** Enable users to clone built-in **Mapping Profiles** or create custom **Mapping Profiles** from scratch in a visual column builder—defining sheets, choosing **Row Granularity** (`document` summary vs `line_item` itemized), adding/removing/renaming/reordering columns mapped to **Document Header** or **Line Item** fields or **Static Values**—and persist those profiles in SQLite for reuse when generating **Exported Workbooks**.

**Blocked by:** 04: Independent Review Status, Batch Approval & Built-In Excel Export

**Status:** ready-for-agent

- [ ] Users can create, clone from a built-in profile, edit, rename, and delete custom **Mapping Profiles** persisted in SQLite across sessions (built-in profiles remain read-only and cannot be deleted or overwritten).
- [ ] Each sheet in a custom **Mapping Profile** supports selecting **Row Granularity** (`document` = one row per **Source Document**; `line_item` = one row per **Line Item** with linked or repeated **Document Header** columns, and graceful handling of zero-line-item documents).
- [ ] Users can add, remove, rename, and reorder columns in the visual builder, mapping each column to any **Document Header** field, **Line Item** field, or **Static Value** (fixed text, code, or Excel formula).
- [ ] Exporting with a custom **Mapping Profile** generates an **Exported Workbook** matching the configured sheets, column order, custom headers, **Row Granularity**, and **Static Values** while preserving export gating (`approved` only) and per-row currency rules.
- [ ] Backend HTTP tests (inspecting generated `.xlsx` files via `openpyxl`) and frontend React integration tests cover custom profile CRUD, column reordering, **Static Values**, and both **Row Granularity** modes.
