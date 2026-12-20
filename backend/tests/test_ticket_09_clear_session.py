import io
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


def _make_payload() -> ExtractedDocumentPayload:
    return ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(vendor_name="Acme Corp", document_number="INV-100", currency="USD", grand_total=150.0),
        line_items=[LineItemInput(sku="A1", description="Widget", quantity=2.0, unit_price=50.0, line_total=100.0)],
    )


def test_clear_session_removes_uploaded_documents_and_files(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider([_make_payload()]))

    with TestClient(app) as client:
        # Upload a document
        res = client.post("/api/uploads", files=[("files", ("inv.png", b"\x89PNG-1", "image/png"))])
        assert res.status_code == 201

        # File should exist on disk
        uploads_dir = settings.uploads_dir
        assert uploads_dir.exists()

        # Check it shows up in documents
        docs = client.get("/api/documents").json()
        assert len(docs) == 1

        # Approve it
        doc_id = docs[0]["id"]
        res = client.patch(f"/api/documents/{doc_id}/review", json={"review_status": "approved"})
        assert res.status_code == 200

        # Clear session
        res = client.post("/api/session/clear")
        assert res.status_code == 204

        # Documents should be empty
        docs = client.get("/api/documents").json()
        assert docs == []

        # Upload directory should be empty
        files = list(uploads_dir.iterdir())
        assert files == []


def test_clear_session_keeps_mapping_profiles(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=FakeExtractionProvider([_make_payload()]))

    with TestClient(app) as client:
        # Upload and approve a doc
        client.post("/api/uploads", files=[("files", ("inv.png", b"\x89PNG-1", "image/png"))])
        docs = client.get("/api/documents").json()
        client.patch(f"/api/documents/{docs[0]['id']}/review", json={"review_status": "approved"})

        # Upload a template
        wb = Workbook()
        ws = wb.active
        ws.title = "Sheet1"
        ws.append(["Vendor Name"])
        buf = io.BytesIO()
        wb.save(buf)
        client.post(
            "/api/mapping-profiles/template",
            files=[("file", ("template.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))],
        )

        # Clear session
        res = client.post("/api/session/clear")
        assert res.status_code == 204

        # Documents should be gone
        docs = client.get("/api/documents").json()
        assert docs == []

        # Mapping profiles should still exist
        profiles = client.get("/api/mapping-profiles").json()
        assert len(profiles) >= 1
