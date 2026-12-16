# 06: Template-Preserving Spreadsheet Template Ingestion & Export

**What to build:** Allow users to upload an existing `.xlsx` **Spreadsheet Template**, auto-detect the target worksheet and header row (while letting the user manually override both in the UI), auto-map matching column headers into a saved **Mapping Profile**, store the original `.xlsx` file, and generate **Exported Workbooks** by populating a copy of that template beneath its header row—preserving title blocks, corporate styling, extra sheets, and formulas.

**Blocked by:** 05: Visual Mapping Profile Builder & Static Values

**Status:** ready-for-agent

- [ ] Uploading an `.xlsx` **Spreadsheet Template** persists the binary template file alongside a new **Mapping Profile** and returns detected sheet names, candidate header row index, and parsed column headers.
- [ ] In the UI, the user can override the auto-detected target sheet and header row index (e.g., headers on row 4 below a logo/title block), triggering re-parsing and auto-mapping of columns to **Document Header** / **Line Item** fields with manual mapping adjustments and **Static Values** supported.
- [ ] Exporting with a template-backed **Mapping Profile** loads a copy of the stored `.xlsx` **Spreadsheet Template** via `openpyxl` and writes mapped rows starting immediately below the configured header row.
- [ ] The **Exported Workbook** preserves all rows above the header row (logos/titles), header styling, column widths/number styles, additional non-target tabs, and existing formulas from the **Spreadsheet Template**.
- [ ] Backend HTTP tests (opening the exported `.xlsx` with `openpyxl` to verify preserved title rows, extra sheets, styling, and appended data starting at `header_row + 1`) and frontend integration tests cover template upload, sheet/header-row override, and export.
