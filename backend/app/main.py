import hashlib
import io
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from openpyxl import load_workbook
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pypdf import PdfReader, PdfWriter

from app import db
from app.config import Settings
from app.excel import generate_exported_workbook, parse_template_workbook
from app.extraction import ExtractionProvider, ExtractionWorker, GeminiExtractionProvider
from app.models import (
    ApprovePassedResponse,
    ExportRequest,
    MappingProfileInput,
    MappingProfileResponse,
    ReviewStatusUpdate,
    SourceDocumentResponse,
    SourceDocumentUpdate,
    UploadBatchResponse,
)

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
        warnings: list[str] = []
        for upload in files:
            mime_type = _resolve_mime_type(upload)
            content = await upload.read()
            filename = upload.filename or f"upload{ALLOWED_MIME_TYPES[mime_type]}"
            if not content:
                raise HTTPException(status_code=400, detail=f"Upload '{filename}' is empty.")

            content_hash = hashlib.sha256(content).hexdigest()
            existing_name = db.find_upload_by_hash(cfg.db_path, content_hash)
            if existing_name is not None:
                warnings.append(
                    f'Skipped duplicate Upload "{filename}" (identical file already uploaded as "{existing_name}").'
                )
                continue

            ext = ALLOWED_MIME_TYPES[mime_type]
            stored_path = cfg.uploads_dir / f"{uuid.uuid4()}{ext}"
            stored_path.write_bytes(content)

            upload_rec = db.create_upload(
                cfg.db_path,
                filename=filename,
                mime_type=mime_type,
                storage_path=stored_path,
                content_hash=content_hash,
                split_pdf=split_pdf,
            )
            uploads.append(upload_rec)

            if split_pdf and mime_type == "application/pdf":
                reader = PdfReader(io.BytesIO(content))
                if len(reader.pages) == 0:
                    raise HTTPException(status_code=400, detail=f"PDF '{filename}' contains no pages.")
                for page_idx, page in enumerate(reader.pages, start=1):
                    writer = PdfWriter()
                    writer.add_page(page)
                    page_path = cfg.uploads_dir / f"{upload_rec.id}_page_{page_idx}.pdf"
                    with page_path.open("wb") as handle:
                        writer.write(handle)
                    source_documents.append(
                        db.create_source_document(
                            cfg.db_path,
                            upload_id=upload_rec.id,
                            file_path=page_path,
                            page_number=page_idx,
                        )
                    )
            else:
                source_documents.append(
                    db.create_source_document(cfg.db_path, upload_id=upload_rec.id, file_path=stored_path)
                )

        if source_documents:
            worker.notify()
        return UploadBatchResponse(uploads=uploads, source_documents=source_documents, warnings=warnings)

    @app.get("/api/documents", response_model=list[SourceDocumentResponse])
    def list_documents() -> list[SourceDocumentResponse]:
        return db.list_source_documents(cfg.db_path)

    @app.get("/api/documents/{doc_id}", response_model=SourceDocumentResponse)
    def get_document(doc_id: str) -> SourceDocumentResponse:
        doc = db.get_source_document(cfg.db_path, doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        return doc

    @app.patch("/api/documents/{doc_id}", response_model=SourceDocumentResponse)
    def update_document(doc_id: str, payload: SourceDocumentUpdate) -> SourceDocumentResponse:
        updated = db.update_source_document(cfg.db_path, doc_id, payload)
        if updated is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        return updated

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

    @app.patch("/api/documents/{doc_id}/review", response_model=SourceDocumentResponse)
    def update_review_status(doc_id: str, payload: ReviewStatusUpdate) -> SourceDocumentResponse:
        updated = db.set_review_status(cfg.db_path, doc_id, payload.review_status)
        if updated is None:
            raise HTTPException(status_code=404, detail="Source Document not found.")
        return updated

    @app.post("/api/documents/approve-passed", response_model=ApprovePassedResponse)
    def approve_passed() -> ApprovePassedResponse:
        return ApprovePassedResponse(approved_count=db.approve_all_passed(cfg.db_path))

    @app.get("/api/mapping-profiles", response_model=list[MappingProfileResponse])
    def list_profiles() -> list[MappingProfileResponse]:
        return db.list_mapping_profiles(cfg.db_path)

    @app.post("/api/mapping-profiles/template", status_code=201, response_model=MappingProfileResponse)
    async def create_profile_from_template(
        file: UploadFile = File(...),
    ) -> MappingProfileResponse:
        if file.content_type not in {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/octet-stream",
            "application/x-zip-compressed",
        }:
            raise HTTPException(status_code=400, detail="Uploaded file is not an .xlsx Spreadsheet Template.")
        content = await file.read()
        try:
            profile = parse_template_workbook(content, suggested_name=file.filename or "Template")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not parse .xlsx template: {exc}")

        # Persist the template workbook alongside the Mapping Profile
        cfg.templates_dir.mkdir(parents=True, exist_ok=True)
        template_id = str(uuid.uuid4())
        template_path = cfg.templates_dir / f"{template_id}{Path(file.filename or 'template.xlsx').suffix}"
        template_path.write_bytes(content)

        created = db.create_mapping_profile(
            cfg.db_path, profile,
            template_filename=file.filename or "template.xlsx",
            template_path=template_path,
        )
        return created

    @app.post("/api/mapping-profiles", status_code=201, response_model=MappingProfileResponse)
    def create_profile(payload: MappingProfileInput) -> MappingProfileResponse:
        return db.create_mapping_profile(cfg.db_path, payload)

    @app.put("/api/mapping-profiles/{profile_id}", response_model=MappingProfileResponse)
    def update_profile(profile_id: str, payload: MappingProfileInput) -> MappingProfileResponse:
        status, updated = db.update_mapping_profile(cfg.db_path, profile_id, payload)
        if status == "not_found" or updated is None:
            raise HTTPException(status_code=404, detail="Mapping Profile not found.")
        if status == "builtin":
            raise HTTPException(status_code=400, detail="Built-in Mapping Profiles cannot be modified; clone instead.")
        return updated

    @app.delete("/api/mapping-profiles/{profile_id}", status_code=204)
    def delete_profile(profile_id: str) -> Response:
        status = db.delete_mapping_profile(cfg.db_path, profile_id)
        if status == "not_found":
            raise HTTPException(status_code=404, detail="Mapping Profile not found.")
        if status == "builtin":
            raise HTTPException(status_code=400, detail="Built-in Mapping Profiles cannot be deleted.")
        return Response(status_code=204)

    @app.post("/api/session/clear", status_code=204)
    def clear_session() -> Response:
        db.clear_session(cfg.db_path, cfg.uploads_dir)
        return Response(status_code=204)

    @app.post("/api/export")
    def export_workbook(payload: ExportRequest) -> Response:
        profile = db.get_mapping_profile(cfg.db_path, payload.mapping_profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail="Mapping Profile not found.")
        approved_docs = db.list_approved_documents(cfg.db_path)
        if not approved_docs:
            raise HTTPException(
                status_code=400,
                detail="No approved Source Documents available for export.",
            )
        content = generate_exported_workbook(profile, approved_docs)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="exported-workbook.xlsx"'},
        )

    return app


app = create_app()
