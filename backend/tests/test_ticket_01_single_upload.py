import time
from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.extraction import ExtractionOutcome, ExtractionProvider
from app.main import create_app
from app.models import DocumentHeader, DocumentType, ExtractedDocumentPayload, LineItemInput


class FakeExtractionProvider(ExtractionProvider):
    def __init__(self, handler):
        self._handler = handler

    async def extract(self, file_path: Path, mime_type: str) -> ExtractionOutcome:
        return self._handler(file_path, mime_type)


def _wait_until_settled(client: TestClient, doc_id: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        res = client.get(f"/api/documents/{doc_id}")
        assert res.status_code == 200
        body = res.json()
        if body["extraction_status"] in ("ready", "failed", "unsupported"):
            return body
        time.sleep(0.02)
    raise AssertionError(f"Document {doc_id} did not settle within {timeout}s")


def test_single_upload_queues_extracts_and_persists_across_restart(tmp_path: Path) -> None:
    def handler(_file_path: Path, _mime_type: str) -> ExtractionOutcome:
        return ExtractionOutcome(
            status="ready",
            payload=ExtractedDocumentPayload(
                document_type=DocumentType.INVOICE,
                header=DocumentHeader(
                    vendor_name="Acme Paper Co",
                    document_number="INV-1001",
                    issue_date="2026-12-01",
                    currency="USD",
                    subtotal=-100.00,
                    tax_total=-10.00,
                    grand_total=-110.00,
                ),
                line_items=[
                    LineItemInput(
                        sku="PAP-1",
                        description="Credit Memo Return",
                        quantity=-2.0,
                        unit="box",
                        unit_price=50.00,
                        line_total=-100.00,
                    )
                ],
            ),
        )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider(handler))

    with TestClient(app) as client:
        res = client.post(
            "/api/uploads",
            files=[("files", ("credit.png", b"\x89PNG\r\n\x1a\nfake-png", "image/png"))],
        )
        assert res.status_code == 201
        data = res.json()
        assert len(data["source_documents"]) == 1
        doc = data["source_documents"][0]
        assert doc["extraction_status"] == "queued"

        settled = _wait_until_settled(client, doc["id"])
        assert settled["extraction_status"] == "ready"
        assert settled["document_type"] == "invoice"
        assert settled["header"]["vendor_name"] == "Acme Paper Co"
        assert settled["header"]["grand_total"] == -110.0
        assert len(settled["line_items"]) == 1

    # Simulate backend restart pointing to the same local SQLite DB and uploads folder
    restarted_app = create_app(settings=settings, extraction_provider=FakeExtractionProvider(handler))
    with TestClient(restarted_app) as client2:
        listed = client2.get("/api/documents")
        assert listed.status_code == 200
        docs = listed.json()
        assert len(docs) == 1
        assert docs[0]["id"] == doc["id"]
        assert docs[0]["extraction_status"] == "ready"
        assert docs[0]["header"]["document_number"] == "INV-1001"


def test_unsupported_document_and_zero_line_item_receipt(tmp_path: Path) -> None:
    def handler(_file_path: Path, mime_type: str) -> ExtractionOutcome:
        if mime_type == "application/pdf":
            return ExtractionOutcome(status="unsupported", error_message="Packing slip has no prices")
        return ExtractionOutcome(
            status="ready",
            payload=ExtractedDocumentPayload(
                document_type=DocumentType.RECEIPT,
                header=DocumentHeader(
                    vendor_name="Corner Cafe",
                    currency="USD",
                    subtotal=12.00,
                    tax_total=1.20,
                    grand_total=13.20,
                ),
                line_items=[],
            ),
        )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider(handler))

    with TestClient(app) as client:
        res1 = client.post(
            "/api/uploads",
            files=[("files", ("packing.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF", "application/pdf"))],
        )
        assert res1.status_code == 201
        doc1 = _wait_until_settled(client, res1.json()["source_documents"][0]["id"])
        assert doc1["extraction_status"] == "unsupported"

        res2 = client.post(
            "/api/uploads",
            files=[("files", ("receipt.webp", b"RIFFxxxxWEBP", "image/webp"))],
        )
        assert res2.status_code == 201
        doc2 = _wait_until_settled(client, res2.json()["source_documents"][0]["id"])
        assert doc2["extraction_status"] == "ready"
        assert doc2["document_type"] == "receipt"
        assert doc2["line_items"] == []


def test_failed_extraction_can_be_retried(tmp_path: Path) -> None:
    attempts = {"count": 0}

    def handler(_file_path: Path, _mime_type: str) -> ExtractionOutcome:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return ExtractionOutcome(status="failed", error_message="Transient API error")
        return ExtractionOutcome(
            status="ready",
            payload=ExtractedDocumentPayload(
                document_type=DocumentType.PURCHASE_ORDER,
                header=DocumentHeader(
                    vendor_name="Steel Supply",
                    document_number="PO-77",
                    currency="EUR",
                    grand_total=500.00,
                ),
                line_items=[],
            ),
        )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider(handler))

    with TestClient(app) as client:
        res = client.post(
            "/api/uploads",
            files=[("files", ("po.jpg", b"\xff\xd8\xff\xe0fake-jpg", "image/jpeg"))],
        )
        assert res.status_code == 201
        doc_id = res.json()["source_documents"][0]["id"]

        failed_doc = _wait_until_settled(client, doc_id)
        assert failed_doc["extraction_status"] == "failed"
        assert "Transient API error" in (failed_doc["error_message"] or "")

        retry_res = client.post(f"/api/documents/{doc_id}/retry")
        assert retry_res.status_code == 200
        assert retry_res.json()["extraction_status"] == "queued"

        recovered = _wait_until_settled(client, doc_id)
        assert recovered["extraction_status"] == "ready"
        assert recovered["document_type"] == "purchase_order"
