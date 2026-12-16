import io
import time
from pathlib import Path
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter

from app.config import Settings
from app.extraction import ExtractionOutcome, ExtractionProvider
from app.main import create_app
from app.models import DocumentHeader, DocumentType, ExtractedDocumentPayload


class FakeExtractionProvider(ExtractionProvider):
    def __init__(self) -> None:
        self.calls: list[tuple[Path, str]] = []

    async def extract(self, file_path: Path, mime_type: str) -> ExtractionOutcome:
        self.calls.append((file_path, mime_type))
        page_count = len(PdfReader(file_path).pages) if mime_type == "application/pdf" else 1
        return ExtractionOutcome(
            status="ready",
            payload=ExtractedDocumentPayload(
                document_type=DocumentType.INVOICE,
                header=DocumentHeader(
                    vendor_name=f"Vendor-{len(self.calls)}",
                    document_number=f"DOC-{len(self.calls)}",
                    currency="USD",
                    grand_total=float(100 * page_count),
                ),
                line_items=[],
            ),
        )


def _make_pdf_bytes(num_pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _wait_all_ready(client: TestClient, expected_count: int, timeout: float = 4.0) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        docs = client.get("/api/documents").json()
        if len(docs) == expected_count and all(d["extraction_status"] == "ready" for d in docs):
            return docs
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for all documents to settle")


def test_batch_upload_and_duplicate_hash_warning(tmp_path: Path) -> None:
    provider = FakeExtractionProvider()
    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=provider)

    pdf_bytes = _make_pdf_bytes(2)
    png_bytes = b"\x89PNG\r\n\x1a\nbatch-image-1"

    with TestClient(app) as client:
        res1 = client.post(
            "/api/uploads",
            files=[
                ("files", ("multi.pdf", pdf_bytes, "application/pdf")),
                ("files", ("receipt.png", png_bytes, "image/png")),
            ],
            data={"split_pdf": "false"},
        )
        assert res1.status_code == 201
        body1 = res1.json()
        assert body1["warnings"] == []
        # Default split_pdf=false: 2-page PDF yields 1 Source Document + 1 PNG yields 1 Source Document
        assert len(body1["source_documents"]) == 2
        _wait_all_ready(client, 2)

        # Re-uploading identical bytes triggers duplicate warning without silently crashing
        res2 = client.post(
            "/api/uploads",
            files=[("files", ("multi-copy.pdf", pdf_bytes, "application/pdf"))],
            data={"split_pdf": "false"},
        )
        assert res2.status_code == 201
        body2 = res2.json()
        assert len(body2["warnings"]) == 1
        assert "multi-copy.pdf" in body2["warnings"][0]
        assert body2["source_documents"] == []


def test_split_pdf_by_page_creates_one_source_document_per_page(tmp_path: Path) -> None:
    provider = FakeExtractionProvider()
    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(settings=settings, extraction_provider=provider)

    three_page_pdf = _make_pdf_bytes(3)

    with TestClient(app) as client:
        res = client.post(
            "/api/uploads",
            files=[("files", ("bundle.pdf", three_page_pdf, "application/pdf"))],
            data={"split_pdf": "true"},
        )
        assert res.status_code == 201
        docs = res.json()["source_documents"]
        assert len(docs) == 3
        assert [d["page_number"] for d in docs] == [1, 2, 3]

        settled = _wait_all_ready(client, 3)
        assert len(settled) == 3
        # Each split artifact fed to ExtractionProvider must be a 1-page PDF (grand_total == 100.0)
        assert all(d["header"]["grand_total"] == 100.0 for d in settled)
