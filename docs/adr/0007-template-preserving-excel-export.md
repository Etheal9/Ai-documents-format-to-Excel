# 0007: Template-Preserving Excel Export

When a user supplies an existing `.xlsx` **Spreadsheet Template**, their workbook often contains title blocks above the headers, corporate styling, formulas, or additional reference sheets that would be lost if we only imported column names. We decided to store the original template file alongside its **Mapping Profile** and populate a copy of that workbook during export—appending mapped rows beneath the target header row—rather than generating an unstyled workbook from scratch.

## Considered Options
- **Header-only extraction into a fresh workbook**: Simpler writer logic, but strips existing formatting, title blocks, formulas, and extra tabs that accounting teams rely on.

## Consequences
- **Mapping Profiles** seeded from a **Spreadsheet Template** carry a binary `.xlsx` reference and target sheet/header-row coordinates (auto-detected on import with manual override) rather than just a flat list of column definitions.
