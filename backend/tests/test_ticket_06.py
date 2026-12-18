import io
import time
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.config import Settings
from app.extraction import ExtractionOutcome, ExtractionProvider
from app.main import create_app
from app.models import DocumentHeader, DocumentType, ExtractedDocumentPayload, LineItemInput


class FakeExtractionProvider(ExtractionProvider):
    def __init__(self, payloads: list[ExtractedDocumentPayload]) -> None:
        self._payloads = list(payloads)

    async def extract(self, _file_path: Path, _mime_type: str) -> ExtractionOutcome:
        return ExtractionOutcome(status="ready", payload=self._payloads.pop(0))


def _make_template_bytes() -> bytes:
    wb = Workbook()

    # Sheet 1: Invoice-like header row with Document Header + Line Item columns
    ws = wb.active
    ws.title = "Invoices"
    ws.append([
        "Vendor Name", "Document Number", "Issue Date", "Currency", "Grand Total",
        "SKU", "Description", "Quantity", "Unit Price", "Line Total",
    ])
    ws.append(["Acme Corp", "INV-100", "2026-01-01", "USD", "150.00", "A1", "Widget", "2", "50.00", "100.00"])

    # Sheet 2: Summary-only sheet (document granularity, no line items)
    ws2 = wb.create_sheet("Summary")
    ws2.append(["Supplier", "Total", "Date"])
    ws2.append(["Beta Ltd", "200.00", "2026-02-01"])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_template_ingestion_creates_mapping_profile(tmp_path: Path) -> None:
    payload = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(vendor_name="Acme Corp", document_number="INV-100", currency="USD", grand_total=150.0),
        line_items=[LineItemInput(sku="A1", description="Widget", quantity=2.0, unit_price=50.0, line_total=100.0)],
    )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider([payload]))

    with TestClient(app) as client:
        # Upload the template
        res = client.post(
            "/api/mapping-profiles/template",
            files=[("file", ("template.xlsx", _make_template_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))],
        )
        assert res.status_code == 201, res.text
        profile = res.json()
        assert profile["name"] == "template"
        assert profile["is_builtin"] is False
        assert profile["template_filename"] == "template.xlsx"

        # Both sheets detected with columns
        sheets_by_name = {s["name"]: s for s in profile["sheets"]}
        assert set(sheets_by_name) >= {"Invoices", "Summary"}

        # Invoices sheet: line_item granularity, header row 1
        inv = sheets_by_name["Invoices"]
        assert inv["row_granularity"] == "line_item"
        assert inv["header_row"] == 1

        # Auto-mapping works: header fields matched
        header_cols = [c for c in inv["columns"] if c["source_kind"] == "header"]
        mapped_fields = {c["header_name"]: c["source_field"] for c in header_cols}
        assert mapped_fields.get("Vendor Name") == "vendor_name"
        assert mapped_fields.get("Document Number") == "document_number"
        assert mapped_fields.get("Currency") == "currency"
        assert mapped_fields.get("Grand Total") == "grand_total"

        # Line item fields matched
        line_cols = [c for c in inv["columns"] if c["source_kind"] == "line_item"]
        line_fields = {c["header_name"]: c["source_field"] for c in line_cols}
        assert line_fields.get("SKU") == "sku"
        assert line_fields.get("Description") == "description"
        assert line_fields.get("Quantity") == "quantity"
        assert line_fields.get("Unit Price") == "unit_price"
        assert line_fields.get("Line Total") == "line_total"

        # Summary sheet: document granularity (no line_item columns)
        summary = sheets_by_name["Summary"]
        assert summary["row_granularity"] == "document"
        assert summary["header_row"] == 1

        # Upload an invoice and export using the new profile
        client.post("/api/uploads", files=[("files", ("inv.png", b"\x89PNG-1", "image/png"))])
        docs = client.get("/api/documents").json()
        doc_id = docs[0]["id"]
        client.patch(f"/api/documents/{doc_id}/review", json={"review_status": "approved"})

        export_res = client.post("/api/export", json={"mapping_profile_id": profile["id"]})
        assert export_res.status_code == 200
