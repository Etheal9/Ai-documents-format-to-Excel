import hashlib
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app import db
from app.config import Settings
from app.extraction import ExtractionProvider, ExtractionWorker, GeminiExtractionProvider
from app.models import SourceDocumentResponse, UploadBatchResponse

ALLOWED_MIME_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

EXTENSION_TO_MIME = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _resolve_mime_type(upload: UploadFile) -> str:
    if upload.content_type in ALLOWED_MIME_TYPES:
        return upload.content_type
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix in EXTENSION_TO_MIME:
        return EXTENSION_TO_MIME[suffix]
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported file format for '{upload.filename}'. Accepted formats: PDF, JPG, PNG, WebP.",
    )


def create_app(
    settings: Settings | None = None,
    extraction_provider: ExtractionProvider | None = None,
) -> FastAPI:
    cfg = settings or Settings()
    provider = extraction_provider or GeminiExtractionProvider(
        api_key=cfg.gemini_api_key,
        model=cfg.gemini_model,
    )
    worker = ExtractionWorker(db_path=cfg.db_path, provider=provider)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        cfg.uploads_dir.mkdir(parents=True, exist_ok=True)
        db.init_db(cfg.db_path)
        worker.start()
        try:
            yield
        finally:
            await worker.stop()

    app = FastAPI(title="AI Document-to-Spreadsheet", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/uploads", status_code=201, response_model=UploadBatchResponse)
    async def submit_uploads(
        files: list[UploadFile] = File(...),
        split_pdf: bool = Form(False),
    ) -> UploadBatchResponse:
        uploads = []
        source_documents = []
        for upload in files:
            mime_type = _resolve_mime_type(upload)
            content = await upload.read()
            if not content:
                raise HTTPException(status_code=400, detail=f"Upload '{upload.filename}' is empty.")
            content_hash = hashlib.sha256(content).hexdigest()
            ext = ALLOWED_MIME_TYPES[mime_type]
            stored_path = cfg.uploads_dir / f"{uuid.uuid4()}{ext}"
            stored_path.write_bytes(content)

            upload_rec = db.create_upload(
                cfg.db_path,
                filename=upload.filename or f"upload{ext}",
                mime_type=mime_type,
                storage_path=stored_path,
                content_hash=content_hash,
                split_pdf=split_pdf,
            )
            uploads.append(upload_rec)
            source_doc = db.create_source_document(cfg.db_path, upload_id=upload_rec.id, file_path=stored_path)
            source_documents.append(source_doc)

        worker.notify()
        return UploadBatchResponse(uploads=uploads, source_documents=source_documents)

    @app.get("/api/documents", response_model=list[SourceDocumentResponse])
    def list_documents() -> list[SourceDocumentResponse]:
        return db.list_source_documents(cfg.db_path)

    @app.get("/api/documents/{doc_id}", response_model=SourceDocumentResponse)
    def get_document(doc_id: str) -> SourceDocumentResponse:
        doc = db.get_source_document(cfg.db_path, doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        return doc

    @app.get("/api/documents/{doc_id}/file")
    def get_document_file(doc_id: str) -> FileResponse:
        resolved = db.get_source_document_file(cfg.db_path, doc_id)
        if resolved is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        file_path, mime_type, filename = resolved
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Stored file not found.")
        return FileResponse(path=file_path, media_type=mime_type, filename=filename)

    @app.post("/api/documents/{doc_id}/retry", response_model=SourceDocumentResponse)
    def retry_document(doc_id: str) -> SourceDocumentResponse:
        existing = db.get_source_document(cfg.db_path, doc_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        retried = db.requeue_document(cfg.db_path, doc_id)
        if retried is None:
            raise HTTPException(status_code=409, detail="Only failed Source Documents can be retried.")
        worker.notify()
        return retried

    return app


app = create_app()
