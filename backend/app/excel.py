import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from app.models import (
    ColumnMapping,
    LineItem,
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
