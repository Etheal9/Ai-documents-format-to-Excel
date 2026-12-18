import io
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from app.models import (
    ColumnMapping,
    LineItem,
    MappingProfileInput,
    MappingProfileResponse,
    RowGranularity,
    SheetMapping,
    SourceDocumentResponse,
)

BUILTIN_PROFILES_DATA: list[dict[str, Any]] = [
    {
        "id": "standard-two-sheet",
        "name": "Standard Two-Sheet",
        "sheets": [
            SheetMapping(
                name="Summary",
                row_granularity=RowGranularity.DOCUMENT,
                columns=[
                    ColumnMapping(header_name="Document Type", source_kind="header", source_field="document_type"),
                    ColumnMapping(header_name="Supplier Name", source_kind="header", source_field="vendor_name"),
                    ColumnMapping(header_name="Document Number", source_kind="header", source_field="document_number"),
                    ColumnMapping(header_name="Issue Date", source_kind="header", source_field="issue_date"),
                    ColumnMapping(header_name="Due Date", source_kind="header", source_field="due_date"),
                    ColumnMapping(header_name="Currency", source_kind="header", source_field="currency"),
                    ColumnMapping(header_name="Subtotal", source_kind="header", source_field="subtotal"),
                    ColumnMapping(header_name="Tax Total", source_kind="header", source_field="tax_total"),
                    ColumnMapping(header_name="Shipping", source_kind="header", source_field="shipping"),
                    ColumnMapping(header_name="Discount", source_kind="header", source_field="discount"),
                    ColumnMapping(header_name="Grand Total", source_kind="header", source_field="grand_total"),
                ],
            ),
            SheetMapping(
                name="Line Items",
                row_granularity=RowGranularity.LINE_ITEM,
                columns=[
                    ColumnMapping(header_name="Document Number", source_kind="header", source_field="document_number"),
                    ColumnMapping(header_name="Supplier Name", source_kind="header", source_field="vendor_name"),
                    ColumnMapping(header_name="Currency", source_kind="header", source_field="currency"),
                    ColumnMapping(header_name="SKU", source_kind="line_item", source_field="sku"),
                    ColumnMapping(header_name="Description", source_kind="line_item", source_field="description"),
                    ColumnMapping(header_name="Quantity", source_kind="line_item", source_field="quantity"),
                    ColumnMapping(header_name="Unit", source_kind="line_item", source_field="unit"),
                    ColumnMapping(header_name="Unit Price", source_kind="line_item", source_field="unit_price"),
                    ColumnMapping(header_name="Tax Amount", source_kind="line_item", source_field="tax_amount"),
                    ColumnMapping(header_name="Line Total", source_kind="line_item", source_field="line_total"),
                ],
            ),
        ],
    },
    {
        "id": "flat-line-item",
        "name": "Flat Line-Item Table",
        "sheets": [
            SheetMapping(
                name="Line Items",
                row_granularity=RowGranularity.LINE_ITEM,
                columns=[
                    ColumnMapping(header_name="Document Type", source_kind="header", source_field="document_type"),
                    ColumnMapping(header_name="Supplier Name", source_kind="header", source_field="vendor_name"),
                    ColumnMapping(header_name="Document Number", source_kind="header", source_field="document_number"),
                    ColumnMapping(header_name="Issue Date", source_kind="header", source_field="issue_date"),
                    ColumnMapping(header_name="Currency", source_kind="header", source_field="currency"),
                    ColumnMapping(header_name="SKU", source_kind="line_item", source_field="sku"),
                    ColumnMapping(header_name="Description", source_kind="line_item", source_field="description"),
                    ColumnMapping(header_name="Quantity", source_kind="line_item", source_field="quantity"),
                    ColumnMapping(header_name="Unit", source_kind="line_item", source_field="unit"),
                    ColumnMapping(header_name="Unit Price", source_kind="line_item", source_field="unit_price"),
                    ColumnMapping(header_name="Line Total", source_kind="line_item", source_field="line_total"),
                    ColumnMapping(header_name="Grand Total", source_kind="header", source_field="grand_total"),
                ],
            )
        ],
    },
    {
        "id": "quickbooks-import",
        "name": "QuickBooks Import",
        "sheets": [
            SheetMapping(
                name="Bills",
                row_granularity=RowGranularity.LINE_ITEM,
                columns=[
                    ColumnMapping(header_name="Vendor", source_kind="header", source_field="vendor_name"),
                    ColumnMapping(header_name="BillNo", source_kind="header", source_field="document_number"),
                    ColumnMapping(header_name="TxnDate", source_kind="header", source_field="issue_date"),
                    ColumnMapping(header_name="DueDate", source_kind="header", source_field="due_date"),
                    ColumnMapping(header_name="Currency", source_kind="header", source_field="currency"),
                    ColumnMapping(header_name="Category", source_kind="static", static_value="Purchases"),
                    ColumnMapping(header_name="Description", source_kind="line_item", source_field="description"),
                    ColumnMapping(header_name="Amount", source_kind="line_item", source_field="line_total"),
                ],
            )
        ],
    },
    {
        "id": "xero-import",
        "name": "Xero Import",
        "sheets": [
            SheetMapping(
                name="Bills",
                row_granularity=RowGranularity.LINE_ITEM,
                columns=[
                    ColumnMapping(header_name="ContactName", source_kind="header", source_field="vendor_name"),
                    ColumnMapping(header_name="InvoiceNumber", source_kind="header", source_field="document_number"),
                    ColumnMapping(header_name="InvoiceDate", source_kind="header", source_field="issue_date"),
                    ColumnMapping(header_name="DueDate", source_kind="header", source_field="due_date"),
                    ColumnMapping(header_name="Currency", source_kind="header", source_field="currency"),
                    ColumnMapping(header_name="Description", source_kind="line_item", source_field="description"),
                    ColumnMapping(header_name="Quantity", source_kind="line_item", source_field="quantity"),
                    ColumnMapping(header_name="UnitAmount", source_kind="line_item", source_field="unit_price"),
                    ColumnMapping(header_name="AccountCode", source_kind="static", static_value="300"),
                    ColumnMapping(header_name="Total", source_kind="line_item", source_field="line_total"),
                ],
            )
        ],
    },
]

_MONETARY_FIELDS = {
    "subtotal",
    "tax_total",
    "shipping",
    "discount",
    "grand_total",
    "unit_price",
    "tax_amount",
    "line_total",
}


def _resolve_cell_value(
    col: ColumnMapping,
    doc: SourceDocumentResponse,
    line_item: LineItem | None,
) -> Any:
    if col.source_kind == "static":
        return col.static_value
    if col.source_kind == "header":
        if col.source_field == "document_type":
            return doc.document_type.value if doc.document_type else None
        if doc.header is None or not col.source_field:
            return None
        return getattr(doc.header, col.source_field, None)
    if col.source_kind == "line_item":
        if line_item is None or not col.source_field:
            return None
        return getattr(line_item, col.source_field, None)
    return None


def _write_sheet_rows(
    ws: Worksheet,
    sheet: SheetMapping,
    documents: list[SourceDocumentResponse],
    write_headers: bool,
) -> None:
    header_row = max(1, sheet.header_row)
    if write_headers:
        for col_idx, col in enumerate(sheet.columns, start=1):
            cell = ws.cell(row=header_row, column=col_idx, value=col.header_name)
            cell.font = Font(bold=True)

    current_row = header_row + 1
    for doc in documents:
        if sheet.row_granularity == RowGranularity.DOCUMENT:
            row_items: list[LineItem | None] = [None]
        else:
            row_items = list(doc.line_items) if doc.line_items else [None]

        for item in row_items:
            for col_idx, col in enumerate(sheet.columns, start=1):
                val = _resolve_cell_value(col, doc, item)
                cell = ws.cell(row=current_row, column=col_idx, value=val)
                # Keep plain 2-decimal number formatting without hardcoded '$' so mixed currencies stay accurate
                if isinstance(val, (int, float)) and col.source_field in _MONETARY_FIELDS:
                    cell.number_format = "0.00"
            current_row += 1


def generate_exported_workbook(
    profile: MappingProfileResponse,
    documents: list[SourceDocumentResponse],
) -> bytes:
    # Template mode: if the profile was ingested from a Spreadsheet Template,
    # load the stored template workbook and append mapped rows below each
    # configured header row, preserving title blocks, styling, formulas,
    # and extra tabs.
    if profile.template_path is not None and profile.template_path.exists():
        wb = load_workbook(profile.template_path)
        # For each sheet in the profile, find matching sheet in template by name
        for sheet in profile.sheets:
            if sheet.name not in wb.sheetnames:
                # Sheet not in template: create it and write fresh
                ws = wb.create_sheet(title=sheet.name)
            else:
                ws = wb[sheet.name]
            # Write rows starting below the configured header row
            _write_sheet_rows_template(ws, sheet, documents)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    wb = Workbook()
    # Remove default sheet after creating mapped sheets
    default_ws = wb.active
    for idx, sheet in enumerate(profile.sheets):
        ws = default_ws if idx == 0 and default_ws is not None else wb.create_sheet(title=sheet.name)
        ws.title = sheet.name
        _write_sheet_rows(ws, sheet, documents, write_headers=True)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _write_sheet_rows_template(ws: Worksheet, sheet: SheetMapping, documents: list[SourceDocumentResponse]) -> None:
    """Write mapped rows starting immediately below the sheet's header_row in an existing worksheet."""
    start_row = max(1, sheet.header_row) + 1

    row = start_row
    for doc in documents:
        if sheet.row_granularity == RowGranularity.DOCUMENT:
            row_items: list[LineItem | None] = [None]
        else:
            row_items = list(doc.line_items) if doc.line_items else [None]

        for item in row_items:
            for col_idx, col in enumerate(sheet.columns, start=1):
                val = _resolve_cell_value(col, doc, item)
                cell = ws.cell(row=row, column=col_idx, value=val)
                # Keep plain 2-decimal number formatting without hardcoded '$'
                if isinstance(val, (int, float)) and col.source_field in _MONETARY_FIELDS:
                    cell.number_format = "0.00"
            row += 1


# --- Template ingestion --------------------------------------------------

# Known field names for auto-mapping (normalized lowercase, no spaces/punct)
_HEADER_FIELD_MAP: dict[str, str] = {
    "vendorname": "vendor_name",
    "vendor_name": "vendor_name",
    "suppliername": "vendor_name",
    "supplier_name": "vendor_name",
    "supplier": "vendor_name",
    "vendor": "vendor_name",
    "company": "vendor_name",
    "payee": "vendor_name",
    "vendortaxid": "vendor_tax_id",
    "vendor_taxid": "vendor_tax_id",
    "taxid": "vendor_tax_id",
    "taxidnumber": "vendor_tax_id",
    "vat": "vendor_tax_id",
    "documentnumber": "document_number",
    "document_number": "document_number",
    "invoicenumber": "document_number",
    "invoicenumber": "document_number",
    "billno": "document_number",
    "bill_no": "document_number",
    "ponumber": "document_number",
    "po_number": "document_number",
    "ordernumber": "document_number",
    "order_number": "document_number",
    "issuedate": "issue_date",
    "issue_date": "issue_date",
    "invoicedate": "issue_date",
    "txndate": "issue_date",
    "date": "issue_date",
    "duedate": "due_date",
    "due_date": "due_date",
    "due": "due_date",
    "currency": "currency",
    "cur": "currency",
    "paymentterms": "payment_terms",
    "payment_terms": "payment_terms",
    "terms": "payment_terms",
    "subtotal": "subtotal",
    "taxtotal": "tax_total",
    "taxtotal": "tax_total",
    "tax": "tax_total",
    "shipping": "shipping",
    "freight": "shipping",
    "discount": "discount",
    "discounts": "discount",
    "grandtotal": "grand_total",
    "grand_total": "grand_total",
    "total": "grand_total",
}

_LINE_ITEM_FIELD_MAP: dict[str, str] = {
    "sku": "sku",
    "itemcode": "sku",
    "item_code": "sku",
    "productcode": "sku",
    "product_code": "sku",
    "description": "description",
    "itemdescription": "description",
    "item_description": "description",
    "name": "description",
    "detail": "description",
    "quantity": "quantity",
    "qty": "quantity",
    "unit": "unit",
    "units": "unit",
    "unitprice": "unit_price",
    "unit_price": "unit_price",
    "taxamount": "tax_amount",
    "tax_amount": "tax_amount",
    "linetotal": "line_total",
    "line_total": "line_total",
    "amount": "line_total",
    "total": "line_total",
}


def _normalize(text: str) -> str:
    return "".join(ch.lower() for ch in text if ch.isalnum() or ch == "_")


def _detect_header_row(ws: Worksheet) -> int | None:
    """Return 1-indexed row number of the most likely header row, or None."""
    # Scan first 20 rows; pick the first row with >=3 non-empty text cells
    # that match at least one known field.
    max_scan = min(20, ws.max_row)
    for row_idx in range(1, max_scan + 1):
        cells = [ws.cell(row=row_idx, column=c) for c in range(1, ws.max_column + 1)]
        text_cells = [str(c.value).strip() for c in cells if c.value is not None and str(c.value).strip()]
        if len(text_cells) < 3:
            continue
        # Count how many match known fields
        matches = sum(1 for t in text_cells if _normalize(t) in _HEADER_FIELD_MAP or _normalize(t) in _LINE_ITEM_FIELD_MAP)
        if matches >= 2:
            return row_idx
    return None


def _build_sheet_mapping(ws: Worksheet, header_row: int) -> SheetMapping:
    # Read column headers from the header row
    columns: list[ColumnMapping] = []
    for col_idx in range(1, ws.max_column + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        raw = str(cell.value).strip() if cell.value is not None else ""
        if not raw:
            continue
        norm = _normalize(raw)
        source_kind: str
        source_field: str | None = None
        if norm in _HEADER_FIELD_MAP:
            source_kind = "header"
            source_field = _HEADER_FIELD_MAP[norm]
        elif norm in _LINE_ITEM_FIELD_MAP:
            source_kind = "line_item"
            source_field = _LINE_ITEM_FIELD_MAP[norm]
        else:
            # Unknown column -> static (user will configure)
            source_kind = "static"
            source_field = None
        columns.append(ColumnMapping(header_name=raw, source_kind=source_kind, source_field=source_field))

    # Heuristic: if any line_item columns present, use LINE_ITEM granularity, else DOCUMENT
    has_line_item = any(c.source_kind == "line_item" for c in columns)
    row_granularity = RowGranularity.LINE_ITEM if has_line_item else RowGranularity.DOCUMENT

    return SheetMapping(name=ws.title, row_granularity=row_granularity, header_row=header_row, columns=columns)


def parse_template_workbook(content: bytes, suggested_name: str = "Template") -> MappingProfileInput:
    """Parse an .xlsx Spreadsheet Template into a MappingProfileInput with auto-detected sheets/columns."""
    wb = load_workbook(io.BytesIO(content), data_only=False)
    sheets: list[SheetMapping] = []

    for ws in wb.worksheets:
        header_row = _detect_header_row(ws)
        if header_row is None:
            # Skip sheet with no recognizable header
            continue
        sheet_mapping = _build_sheet_mapping(ws, header_row)
        if sheet_mapping.columns:
            sheets.append(sheet_mapping)

    if not sheets:
        raise ValueError("No sheets with recognizable headers found in template.")

    # Derive profile name from filename
    name = suggested_name
    if name.lower().endswith(".xlsx"):
        name = name[:-5]
    return MappingProfileInput(name=name, sheets=sheets)
