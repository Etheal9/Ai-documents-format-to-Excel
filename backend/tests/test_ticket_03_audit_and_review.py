import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.extraction import ExtractionOutcome, ExtractionProvider
from app.main import create_app
from app.models import DocumentHeader, DocumentType, ExtractedDocumentPayload, LineItemInput


class FakeExtractionProvider(ExtractionProvider):
    def __init__(self, payloads: list[ExtractedDocumentPayload]) -> None:
        self._payloads = list(payloads)

    async def extract(self, _file_path: Path, _mime_type: str) -> ExtractionOutcome:
        return ExtractionOutcome(status="ready", payload=self._payloads.pop(0))


def _wait_ready(client: TestClient, doc_id: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/documents/{doc_id}").json()
        if body["extraction_status"] == "ready":
            return body
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for document")


def test_math_audit_detects_mismatch_warning_and_recalculates_on_edit(tmp_path: Path) -> None:
    payload_mismatch = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(
            vendor_name="Acme Supply",
            document_number="INV-301",
            currency="USD",
            subtotal=100.00,
            tax_total=10.00,
            grand_total=110.00,
        ),
        line_items=[
            LineItemInput(
                sku="A1",
                description="Widget",
                quantity=8.0,  # misread 2 as 8 -> 8 * 50 != 100
                unit="ea",
                unit_price=50.00,
                line_total=100.00,
            )
        ],
    )
    payload_summary_warning = ExtractedDocumentPayload(
        document_type=DocumentType.RECEIPT,
        header=DocumentHeader(
            vendor_name="Quick Mart",
            currency="USD",
            grand_total=15.75,
        ),
        line_items=[],
    )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(
        settings=settings,
        extraction_provider=FakeExtractionProvider([payload_mismatch, payload_summary_warning]),
    )

    with TestClient(app) as client:
        res1 = client.post(
            "/api/uploads",
            files=[("files", ("inv.png", b"\x89PNG\r\n\x1a\ninv301", "image/png"))],
        )
        doc1_id = res1.json()["source_documents"][0]["id"]
        doc1 = _wait_ready(client, doc1_id)

        assert doc1["audit_status"] == "mismatch"
        assert 0 in doc1["audit_details"]["mismatched_line_indices"]

        # Fix quantity from 8 -> 2 via Document Review edit
        patch_res = client.patch(
            f"/api/documents/{doc1_id}",
            json={
                "document_type": "invoice",
                "header": doc1["header"],
                "line_items": [
                    {
                        "sku": "A1",
                        "description": "Widget",
                        "quantity": 2.0,
                        "unit": "ea",
                        "unit_price": 50.00,
                        "line_total": 100.00,
                    }
                ],
            },
        )
        assert patch_res.status_code == 200
        updated = patch_res.json()
        assert updated["audit_status"] == "passed"
        assert updated["audit_details"]["mismatched_line_indices"] == []

        # Summary-only receipt without subtotal breakdown reports warning (and can still have 0 line items)
        res2 = client.post(
            "/api/uploads",
            files=[("files", ("rcpt.png", b"\x89PNG\r\n\x1a\nrcpt", "image/png"))],
        )
        doc2_id = res2.json()["source_documents"][0]["id"]
        doc2 = _wait_ready(client, doc2_id)
        assert doc2["audit_status"] == "warning"


def test_potential_duplicate_source_documents_flagged_by_supplier_and_number(tmp_path: Path) -> None:
    p1 = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(vendor_name="North Star Logistics", document_number="INV-900", grand_total=50.0),
        line_items=[],
    )
    p2 = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(vendor_name="north star logistics ", document_number="inv-900", grand_total=50.0),
        line_items=[],
    )
    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider([p1, p2]))

    with TestClient(app) as client:
        d1 = client.post("/api/uploads", files=[("files", ("a.png", b"\x89PNG-a", "image/png"))]).json()["source_documents"][0]["id"]
        d2 = client.post("/api/uploads", files=[("files", ("b.png", b"\x89PNG-b", "image/png"))]).json()["source_documents"][0]["id"]
        settled1 = _wait_ready(client, d1)
        settled2 = _wait_ready(client, d2)

        assert d2 in settled1["duplicate_document_ids"]
        assert d1 in settled2["duplicate_document_ids"]

