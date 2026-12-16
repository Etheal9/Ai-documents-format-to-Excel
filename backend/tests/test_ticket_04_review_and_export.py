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


def _wait_all_ready(client: TestClient, count: int, timeout: float = 4.0) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        docs = client.get("/api/documents").json()
        if len(docs) == count and all(d["extraction_status"] == "ready" for d in docs):
            return docs
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for extraction")


def test_review_status_batch_approval_gating_and_mixed_currency_export(tmp_path: Path) -> None:
    p_usd_passed = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(
            vendor_name="Acme USD",
            document_number="INV-1",
            issue_date="2026-12-01",
            currency="USD",
            subtotal=100.0,
            tax_total=10.0,
            grand_total=110.0,
        ),
        line_items=[
            LineItemInput(sku="S1", description="Paper", quantity=2.0, unit="box", unit_price=50.0, line_total=100.0)
        ],
    )
    p_eur_mismatch = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(
            vendor_name="Euro Vendor",
            document_number="EU-2",
            issue_date="2026-12-02",
            currency="EUR",
            subtotal=200.0,
            tax_total=0.0,
            grand_total=205.0,  # vendor typo: 200 != 205
        ),
        line_items=[
            LineItemInput(sku="E1", description="Bolts", quantity=4.0, unit="kg", unit_price=50.0, line_total=200.0)
        ],
    )
    p_pending = ExtractedDocumentPayload(
        document_type=DocumentType.RECEIPT,
        header=DocumentHeader(vendor_name="Pending Cafe", document_number="R-3", currency="USD", grand_total=12.0),
        line_items=[],
    )
    p_excluded = ExtractedDocumentPayload(
        document_type=DocumentType.INVOICE,
        header=DocumentHeader(vendor_name="Duplicate Co", document_number="DUP-4", currency="USD", subtotal=50.0, grand_total=50.0),
        line_items=[LineItemInput(description="Item", quantity=1.0, unit_price=50.0, line_total=50.0)],
    )

    settings = Settings(data_dir=tmp_path / "data", gemini_api_key="test-key")
    app = create_app(
        settings=settings,
        extraction_provider=FakeExtractionProvider([p_usd_passed, p_eur_mismatch, p_pending, p_excluded]),
    )

    with TestClient(app) as client:
        for name, data in [
            ("1.png", b"\x89PNG-1"),
            ("2.png", b"\x89PNG-2"),
            ("3.png", b"\x89PNG-3"),
            ("4.png", b"\x89PNG-4"),
        ]:
            assert client.post("/api/uploads", files=[("files", (name, data, "image/png"))]).status_code == 201

        docs = _wait_all_ready(client, 4)
        by_num = {d["header"]["document_number"]: d for d in docs}
        assert all(d["review_status"] == "pending" for d in docs)

        # Export fails cleanly when nothing is approved yet
        profiles = client.get("/api/mapping-profiles").json()
        assert {p["id"] for p in profiles} >= {
            "standard-two-sheet",
            "flat-line-item",
            "quickbooks-import",
            "xero-import",
        }
        empty_export = client.post("/api/export", json={"mapping_profile_id": "standard-two-sheet"})
        assert empty_export.status_code == 400

        # Exclude DUP-4 first, then Approve All Passed (only INV-1 is passed & pending)
        res_excl = client.patch(
            f"/api/documents/{by_num['DUP-4']['id']}/review",
            json={"review_status": "excluded"},
        )
        assert res_excl.status_code == 200
        assert res_excl.json()["review_status"] == "excluded"

        approve_batch = client.post("/api/documents/approve-passed")
        assert approve_batch.status_code == 200
        assert approve_batch.json()["approved_count"] == 1

        # Explicitly approve EU-2 despite mismatch Audit Status
        res_eur = client.patch(
            f"/api/documents/{by_num['EU-2']['id']}/review",
            json={"review_status": "approved"},
        )
        assert res_eur.status_code == 200
        assert res_eur.json()["review_status"] == "approved"
        assert res_eur.json()["audit_status"] == "mismatch"

        # Export Standard Two-Sheet -> only INV-1 (USD) and EU-2 (EUR) appear; R-3 & DUP-4 omitted
        export_res = client.post("/api/export", json={"mapping_profile_id": "standard-two-sheet"})
        assert export_res.status_code == 200
        assert (
            export_res.headers["content-type"]
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        wb = load_workbook(io.BytesIO(export_res.content), data_only=False)
        assert wb.sheetnames == ["Summary", "Line Items"]
        summary_rows = list(wb["Summary"].iter_rows(values_only=True))
        assert len(summary_rows) == 3  # header + 2 approved documents
        headers = list(summary_rows[0])
        num_idx = headers.index("Document Number")
        curr_idx = headers.index("Currency")
        total_idx = headers.index("Grand Total")
        exported_nums = [r[num_idx] for r in summary_rows[1:]]
        assert exported_nums == ["INV-1", "EU-2"]
        assert [r[curr_idx] for r in summary_rows[1:]] == ["USD", "EUR"]
        assert [r[total_idx] for r in summary_rows[1:]] == [110.0, 205.0]
        # Verify no hardcoded '$' number format on mixed-currency numeric cells and no cross-currency SUM row
        for row_idx in (2, 3):
            cell_fmt = wb["Summary"].cell(row=row_idx, column=total_idx + 1).number_format
            assert "$" not in (cell_fmt or "")
