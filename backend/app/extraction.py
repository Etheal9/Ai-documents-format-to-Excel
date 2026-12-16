import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel

from app import db
from app.models import ExtractedDocumentPayload, ExtractionStatus


@dataclass
class ExtractionOutcome:
    status: Literal["ready", "failed", "unsupported"]
    payload: ExtractedDocumentPayload | None = None
    error_message: str | None = None


class ExtractionProvider:
    async def extract(self, file_path: Path, mime_type: str) -> ExtractionOutcome:
        raise NotImplementedError


class _GeminiEnvelope(BaseModel):
    supported: bool
    unsupported_reason: str | None = None
    document: ExtractedDocumentPayload | None = None


_EXTRACTION_PROMPT = """
You extract structured accounting and procurement data from financial documents.
Supported canonical types ONLY:
- "invoice" (commercial bills requesting payment, including credit memos using negative quantities/amounts)
- "receipt" (proof of payment for a completed purchase, which may have zero line items)
- "purchase_order" (buyer-issued authorization specifying items, quantities, and agreed prices)

If the document is NOT one of these three financial/procurement types (for example, a packing slip without prices, a quote, or an unrelated photo), set supported=false and explain in unsupported_reason.
Otherwise set supported=true and populate document with exact extracted numbers (never invent missing fields; leave unknown fields null, preserve the original 3-letter currency code when present, and keep line_items empty if none exist).
""".strip()


class GeminiExtractionProvider(ExtractionProvider):
    def __init__(self, api_key: str | None, model: str = "gemini-2.5-flash") -> None:
        self._api_key = api_key
        self._model = model

    async def extract(self, file_path: Path, mime_type: str) -> ExtractionOutcome:
        if not self._api_key:
            return ExtractionOutcome(
                status="failed",
                error_message="GEMINI_API_KEY is not configured on the server.",
            )
        try:
            file_bytes = file_path.read_bytes()
            client = genai.Client(api_key=self._api_key)

            def _call() -> _GeminiEnvelope:
                contents = types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                        types.Part.from_text(text=_EXTRACTION_PROMPT),
                    ],
                )
                response = client.models.generate_content(
                    model=self._model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_GeminiEnvelope,
                        temperature=0.0,
                    ),
                )
                if response.parsed is not None and isinstance(response.parsed, _GeminiEnvelope):
                    return response.parsed
                return _GeminiEnvelope.model_validate_json(response.text or "{}")

            parsed = await asyncio.to_thread(_call)
            if not parsed.supported or parsed.document is None:
                return ExtractionOutcome(
                    status="unsupported",
                    error_message=parsed.unsupported_reason or "Document is not an Invoice, Receipt, or Purchase Order.",
                )
            return ExtractionOutcome(status="ready", payload=parsed.document)
        except Exception as exc:
            return ExtractionOutcome(status="failed", error_message=str(exc))


class ExtractionWorker:
    def __init__(self, db_path: Path, provider: ExtractionProvider) -> None:
        self._db_path = db_path
        self._provider = provider
        self._wake_event = asyncio.Event()
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop())
        self._wake_event.set()

    def notify(self) -> None:
        self._wake_event.set()

    async def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._task is not None:
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            claimed = db.claim_next_queued_document(self._db_path)
            if claimed is None:
                self._wake_event.clear()
                if self._stop_event.is_set():
                    break
                try:
                    await asyncio.wait_for(self._wake_event.wait(), timeout=0.5)
                except asyncio.TimeoutError:
                    pass
                continue

            doc_id, file_path, mime_type = claimed
            try:
                outcome = await self._provider.extract(file_path, mime_type)
            except Exception as exc:
                outcome = ExtractionOutcome(status="failed", error_message=str(exc))

            if outcome.status == "ready" and outcome.payload is not None:
                db.save_extraction_success(self._db_path, doc_id, outcome.payload)
            elif outcome.status == "unsupported":
                db.mark_extraction_terminal(
                    self._db_path, doc_id, ExtractionStatus.UNSUPPORTED, outcome.error_message
                )
            else:
                db.mark_extraction_terminal(
                    self._db_path,
                    doc_id,
                    ExtractionStatus.FAILED,
                    outcome.error_message or "Structured Extraction failed.",
                )
