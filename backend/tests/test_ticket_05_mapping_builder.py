import io
import time
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.config import Settings
from app.extraction import ExtractionOutcome, ExtractionProvider
from app.main import create_app
from app.models import DocumentHeader, DocumentType, ExtractedDocumentPayload, LineItemInput


class FakeExtractionProvider(ExtractionProvider):
    def __init__(self, payloads: list[ExtractedDocumentPayload]) -> None:
        self._payloads = list(payloads)

    async def extract(self, _file_path: Path, _mime_type: str) -> ExtractionOutcome:
        return ExtractionOutcome(status="ready", payload=self._payloads.pop(0))


def _wait_ready(client: TestClient, count: int) -> None:
    deadline = time.monotonic() + 4.0
    while time.monotonic() < deadline:
        docs = client.get("/api/documents").json()
        if len(docs) == count and all(d["extraction_status"] == "ready" for d in docs):
            return
        time.sleep(0.02)
    raise AssertionError("Timed out")


def test_custom_mapping_profile_crud_static_values_and_granularity(tmp_path: Path) -> None:
    p_po = ExtractedDocumentPayload(
        document_type=DocumentType.PURCHASE_ORDER,
        header=DocumentHeader(vendor_name="Metal Corp", document_number="PO-55", currency="USD", grand_total=300.0),
        line_items=[
            LineItemInput(sku="M1", description="Steel Rod", quantity=3.0, unit_price=100.0, line_total=300.0)
        ],
    )
    p_receipt_no_lines = ExtractedDocumentPayload(
        document_type=DocumentType.RECEIPT,
        header=DocumentHeader(vendor_name="Coffee Shop", document_number="R-9", currency="USD", grand_total=8.5),
        line_items=[],
    )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider([p_po, p_receipt_no_lines]))

    with TestClient(app) as client:
        client.post("/api/uploads", files=[("files", ("po.png", b"\x89PNG-po", "image/png"))])
        client.post("/api/uploads", files=[("files", ("r.png", b"\x89PNG-r", "image/png"))])
        _wait_ready(client, 2)
        for d in client.get("/api/documents").json():
            client.patch(f"/api/documents/{d['id']}/review", json={"review_status": "approved"})

        # Built-in profiles are immutable
        assert client.delete("/api/mapping-profiles/standard-two-sheet").status_code == 400

        # Create custom Mapping Profile with reordered columns, Static Value, and both Row Granularities
        create_res = client.post(
            "/api/mapping-profiles",
            json={
                "name": "Distributor ERP",
                "sheets": [
                    {
                        "name": "Items",
                        "row_granularity": "line_item",
                        "header_row": 1,
                        "columns": [
                            {"header_name": "GL Code", "source_kind": "static", "static_value": "5010"},
                            {"header_name": "Doc #", "source_kind": "header", "source_field": "document_number"},
                            {"header_name": "SKU", "source_kind": "line_item", "source_field": "sku"},
                            {"header_name": "Item Total", "source_kind": "line_item", "source_field": "line_total"},
                        ],
                    },
                    {
                        "name": "Docs",
                        "row_granularity": "document",
                        "header_row": 1,
                        "columns": [
                            {"header_name": "Supplier", "source_kind": "header", "source_field": "vendor_name"},
                            {"header_name": "Total", "source_kind": "header", "source_field": "grand_total"},
                        ],
                    },
                ],
            },
        )
        assert create_res.status_code == 201
        profile = create_res.json()
        assert profile["is_builtin"] is False

        # Export using the custom profile
        export_res = client.post("/api/export", json={"mapping_profile_id": profile["id"]})
        assert export_res.status_code == 200
        wb = load_workbook(io.BytesIO(export_res.content))
        assert wb.sheetnames == ["Items", "Docs"]
        items_rows = list(wb["Items"].iter_rows(values_only=True))
        assert items_rows[0] == ("GL Code", "Doc #", "SKU", "Item Total")
        assert items_rows[1] == ("5010", "PO-55", "M1", 300.0)
        # Zero-line-item receipt still emits 1 fallback row with Static Value & header fields
        assert items_rows[2] == ("5010", "R-9", None, None)

        docs_rows = list(wb["Docs"].iter_rows(values_only=True))
        assert docs_rows == [("Supplier", "Total"), ("Metal Corp", 300.0), ("Coffee Shop", 8.5)]

        # Update & delete custom profile
        upd_res = client.put(
            f"/api/mapping-profiles/{profile['id']}",
            json={"name": "Distributor ERP v2", "sheets": profile["sheets"]},
        )
        assert upd_res.status_code == 200
        assert upd_res.json()["name"] == "Distributor ERP v2"

        del_res = client.delete(f"/api/mapping-profiles/{profile['id']}")
        assert del_res.status_code == 204
        assert all(p["id"] != profile["id"] for p in client.get("/api/mapping-profiles").json())
