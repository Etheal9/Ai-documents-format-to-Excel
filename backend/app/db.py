import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.audit import run_math_audit
from app.excel import BUILTIN_PROFILES_DATA
from app.models import (
    AuditDetails,
    AuditStatus,
    DocumentHeader,
    DocumentType,
    ExtractedDocumentPayload,
    ExtractionStatus,
    LineItem,
    LineItemInput,
    MappingProfileInput,
    MappingProfileResponse,
    ReviewStatus,
    SheetMapping,
    SourceDocumentResponse,
    SourceDocumentUpdate,
    UploadResponse,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS uploads (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                split_pdf INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS source_documents (
                id TEXT PRIMARY KEY,
                upload_id TEXT NOT NULL REFERENCES uploads(id) ON DELETE CASCADE,
                file_path TEXT NOT NULL,
                page_number INTEGER,
                extraction_status TEXT NOT NULL,
                error_message TEXT,
                document_type TEXT,
                header_json TEXT,
                audit_status TEXT,
                audit_details_json TEXT,
                review_status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mapping_profiles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                is_builtin INTEGER NOT NULL DEFAULT 0,
                template_filename TEXT,
                template_path TEXT,
                sheets_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS line_items (
                id TEXT PRIMARY KEY,
                source_document_id TEXT NOT NULL REFERENCES source_documents(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                sku TEXT,
                description TEXT NOT NULL,
                quantity REAL,
                unit TEXT,
                unit_price REAL,
                tax_amount REAL,
                line_total REAL
            );
            """
        )
        # Re-queue any jobs left mid-flight from a prior crash/restart
        conn.execute(
            "UPDATE source_documents SET extraction_status = ?, updated_at = ? WHERE extraction_status = ?",
            (ExtractionStatus.QUEUED.value, _utc_now(), ExtractionStatus.PROCESSING.value),
        )
        now = _utc_now()
        for profile in BUILTIN_PROFILES_DATA:
            sheets_json = json.dumps([s.model_dump() for s in profile["sheets"]])
            conn.execute(
                """
                INSERT OR IGNORE INTO mapping_profiles (
                    id, name, is_builtin, sheets_json, created_at, updated_at
                ) VALUES (?, ?, 1, ?, ?, ?)
                """,
                (profile["id"], profile["name"], sheets_json, now, now),
            )
        conn.commit()


def find_upload_by_hash(db_path: Path, content_hash: str) -> str | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT filename FROM uploads WHERE content_hash = ? LIMIT 1",
            (content_hash,),
        ).fetchone()
        return str(row["filename"]) if row is not None else None


def create_upload(
    db_path: Path,
    filename: str,
    mime_type: str,
    storage_path: Path,
    content_hash: str,
    split_pdf: bool = False,
) -> UploadResponse:
    upload_id = str(uuid.uuid4())
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO uploads (id, filename, mime_type, storage_path, content_hash, split_pdf, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (upload_id, filename, mime_type, str(storage_path), content_hash, int(split_pdf), now),
        )
        conn.commit()
    return UploadResponse(
        id=upload_id,
        filename=filename,
        mime_type=mime_type,
        content_hash=content_hash,
        split_pdf=split_pdf,
        created_at=now,
    )


def create_source_document(
    db_path: Path,
    upload_id: str,
    file_path: Path,
    page_number: int | None = None,
) -> SourceDocumentResponse:
    doc_id = str(uuid.uuid4())
    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO source_documents (
                id, upload_id, file_path, page_number, extraction_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (doc_id, upload_id, str(file_path), page_number, ExtractionStatus.QUEUED.value, now, now),
        )
        conn.commit()
    doc = get_source_document(db_path, doc_id)
    assert doc is not None
    return doc


def claim_next_queued_document(db_path: Path) -> tuple[str, Path, str] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT sd.id, sd.file_path, u.mime_type
            FROM source_documents sd
            JOIN uploads u ON u.id = sd.upload_id
            WHERE sd.extraction_status = ?
            ORDER BY sd.created_at ASC
            LIMIT 1
            """,
            (ExtractionStatus.QUEUED.value,),
        ).fetchone()
        if row is None:
            return None
        updated = conn.execute(
            """
            UPDATE source_documents
            SET extraction_status = ?, updated_at = ?
            WHERE id = ? AND extraction_status = ?
            """,
            (ExtractionStatus.PROCESSING.value, _utc_now(), row["id"], ExtractionStatus.QUEUED.value),
        )
        conn.commit()
        if updated.rowcount == 0:
            return None
        return row["id"], Path(row["file_path"]), row["mime_type"]


def _replace_document_content(
    conn: sqlite3.Connection,
    doc_id: str,
    document_type: DocumentType,
    header: DocumentHeader,
    line_items: list[LineItemInput],
) -> None:
    audit_status, audit_details = run_math_audit(header, line_items)
    now = _utc_now()
    conn.execute(
        """
        UPDATE source_documents
        SET extraction_status = ?, error_message = NULL, document_type = ?, header_json = ?,
            audit_status = ?, audit_details_json = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            ExtractionStatus.READY.value,
            document_type.value,
            header.model_dump_json(),
            audit_status.value,
            audit_details.model_dump_json(),
            now,
            doc_id,
        ),
    )
    conn.execute("DELETE FROM line_items WHERE source_document_id = ?", (doc_id,))
    for idx, item in enumerate(line_items):
        conn.execute(
            """
            INSERT INTO line_items (
                id, source_document_id, position, sku, description, quantity, unit, unit_price, tax_amount, line_total
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                doc_id,
                idx,
                item.sku,
                item.description,
                item.quantity,
                item.unit,
                item.unit_price,
                item.tax_amount,
                item.line_total,
            ),
        )


def save_extraction_success(db_path: Path, doc_id: str, payload: ExtractedDocumentPayload) -> None:
    with get_connection(db_path) as conn:
        exists = conn.execute("SELECT 1 FROM source_documents WHERE id = ?", (doc_id,)).fetchone()
        if exists is None:
            return
        _replace_document_content(conn, doc_id, payload.document_type, payload.header, payload.line_items)
        conn.commit()


def update_source_document(
    db_path: Path, doc_id: str, update: SourceDocumentUpdate
) -> SourceDocumentResponse | None:
    with get_connection(db_path) as conn:
        exists = conn.execute("SELECT 1 FROM source_documents WHERE id = ?", (doc_id,)).fetchone()
        if exists is None:
            return None
        _replace_document_content(conn, doc_id, update.document_type, update.header, update.line_items)
        conn.commit()
    return get_source_document(db_path, doc_id)


def mark_extraction_terminal(
    db_path: Path,
    doc_id: str,
    status: ExtractionStatus,
    error_message: str | None = None,
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE source_documents
            SET extraction_status = ?, error_message = ?, updated_at = ?
            WHERE id = ?
            """,
            (status.value, error_message, _utc_now(), doc_id),
        )
        conn.commit()


def requeue_document(db_path: Path, doc_id: str) -> SourceDocumentResponse | None:
    with get_connection(db_path) as conn:
        updated = conn.execute(
            """
            UPDATE source_documents
            SET extraction_status = ?, error_message = NULL, updated_at = ?
            WHERE id = ? AND extraction_status = ?
            """,
            (ExtractionStatus.QUEUED.value, _utc_now(), doc_id, ExtractionStatus.FAILED.value),
        )
        conn.commit()
        if updated.rowcount == 0:
            return None
    return get_source_document(db_path, doc_id)


def _row_to_source_document(conn: sqlite3.Connection, row: sqlite3.Row) -> SourceDocumentResponse:
    item_rows = conn.execute(
        """
        SELECT id, position, sku, description, quantity, unit, unit_price, tax_amount, line_total
        FROM line_items
        WHERE source_document_id = ?
        ORDER BY position ASC
        """,
        (row["id"],),
    ).fetchall()
    line_items = [
        LineItem(
            id=r["id"],
            position=r["position"],
            sku=r["sku"],
            description=r["description"],
            quantity=r["quantity"],
            unit=r["unit"],
            unit_price=r["unit_price"],
            tax_amount=r["tax_amount"],
            line_total=r["line_total"],
        )
        for r in item_rows
    ]
    header = DocumentHeader.model_validate(json.loads(row["header_json"])) if row["header_json"] else None
    doc_type = DocumentType(row["document_type"]) if row["document_type"] else None
    audit_status = AuditStatus(row["audit_status"]) if row["audit_status"] else None
    audit_details = (
        AuditDetails.model_validate(json.loads(row["audit_details_json"])) if row["audit_details_json"] else None
    )
    return SourceDocumentResponse(
        id=row["id"],
        upload_id=row["upload_id"],
        filename=row["filename"],
        mime_type=row["mime_type"],
        page_number=row["page_number"],
        extraction_status=ExtractionStatus(row["extraction_status"]),
        error_message=row["error_message"],
        document_type=doc_type,
        header=header,
        line_items=line_items,
        audit_status=audit_status,
        audit_details=audit_details,
        review_status=ReviewStatus(row["review_status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _duplicate_key(doc: SourceDocumentResponse) -> tuple[str, str] | None:
    if doc.header is None:
        return None
    vendor = " ".join((doc.header.vendor_name or "").lower().split())
    number = " ".join((doc.header.document_number or "").lower().split())
    if not vendor or not number:
        return None
    return vendor, number


def _populate_duplicates(docs: list[SourceDocumentResponse]) -> list[SourceDocumentResponse]:
    groups: dict[tuple[str, str], list[str]] = {}
    for doc in docs:
        key = _duplicate_key(doc)
        if key is not None:
            groups.setdefault(key, []).append(doc.id)
    for doc in docs:
        key = _duplicate_key(doc)
        if key is not None:
            doc.duplicate_document_ids = [other_id for other_id in groups[key] if other_id != doc.id]
    return docs


def list_source_documents(db_path: Path) -> list[SourceDocumentResponse]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT sd.*, u.filename, u.mime_type
            FROM source_documents sd
            JOIN uploads u ON u.id = sd.upload_id
            ORDER BY sd.created_at ASC, COALESCE(sd.page_number, 0) ASC
            """
        ).fetchall()
        docs = [_row_to_source_document(conn, row) for row in rows]
        return _populate_duplicates(docs)


def get_source_document(db_path: Path, doc_id: str) -> SourceDocumentResponse | None:
    docs = list_source_documents(db_path)
    for doc in docs:
        if doc.id == doc_id:
            return doc
    return None


def set_review_status(
    db_path: Path, doc_id: str, review_status: ReviewStatus
) -> SourceDocumentResponse | None:
    with get_connection(db_path) as conn:
        updated = conn.execute(
            "UPDATE source_documents SET review_status = ?, updated_at = ? WHERE id = ?",
            (review_status.value, _utc_now(), doc_id),
        )
        conn.commit()
        if updated.rowcount == 0:
            return None
    return get_source_document(db_path, doc_id)


def approve_all_passed(db_path: Path) -> int:
    with get_connection(db_path) as conn:
        updated = conn.execute(
            """
            UPDATE source_documents
            SET review_status = ?, updated_at = ?
            WHERE extraction_status = ? AND audit_status = ? AND review_status = ?
            """,
            (
                ReviewStatus.APPROVED.value,
                _utc_now(),
                ExtractionStatus.READY.value,
                AuditStatus.PASSED.value,
                ReviewStatus.PENDING.value,
            ),
        )
        conn.commit()
        return int(updated.rowcount)


def list_approved_documents(db_path: Path) -> list[SourceDocumentResponse]:
    return [d for d in list_source_documents(db_path) if d.review_status == ReviewStatus.APPROVED]


def _row_to_mapping_profile(row: sqlite3.Row) -> MappingProfileResponse:
    sheets = [SheetMapping.model_validate(s) for s in json.loads(row["sheets_json"])]
    template_path = Path(row["template_path"]) if row["template_path"] else None
    return MappingProfileResponse(
        id=row["id"],
        name=row["name"],
        is_builtin=bool(row["is_builtin"]),
        template_filename=row["template_filename"],
        template_path=template_path,
        sheets=sheets,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_mapping_profiles(db_path: Path) -> list[MappingProfileResponse]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM mapping_profiles ORDER BY is_builtin DESC, created_at ASC"
        ).fetchall()
        return [_row_to_mapping_profile(r) for r in rows]


def get_mapping_profile(db_path: Path, profile_id: str) -> MappingProfileResponse | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM mapping_profiles WHERE id = ?", (profile_id,)).fetchone()
        return _row_to_mapping_profile(row) if row is not None else None


def create_mapping_profile(
    db_path: Path,
    payload: MappingProfileInput,
    template_filename: str | None = None,
    template_path: Path | None = None,
) -> MappingProfileResponse:
    profile_id = str(uuid.uuid4())
    now = _utc_now()
    sheets_json = json.dumps([s.model_dump() for s in payload.sheets])
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO mapping_profiles (
                id, name, is_builtin, template_filename, template_path, sheets_json, created_at, updated_at
            ) VALUES (?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                profile_id,
                payload.name.strip(),
                template_filename,
                str(template_path) if template_path is not None else None,
                sheets_json,
                now,
                now,
            ),
        )
        conn.commit()
    created = get_mapping_profile(db_path, profile_id)
    assert created is not None
    return created


def update_mapping_profile(
    db_path: Path, profile_id: str, payload: MappingProfileInput
) -> tuple[str, MappingProfileResponse | None]:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT is_builtin FROM mapping_profiles WHERE id = ?", (profile_id,)).fetchone()
        if row is None:
            return "not_found", None
        if row["is_builtin"]:
            return "builtin", None
        sheets_json = json.dumps([s.model_dump() for s in payload.sheets])
        conn.execute(
            "UPDATE mapping_profiles SET name = ?, sheets_json = ?, updated_at = ? WHERE id = ?",
            (payload.name.strip(), sheets_json, _utc_now(), profile_id),
        )
        conn.commit()
    return "ok", get_mapping_profile(db_path, profile_id)


def delete_mapping_profile(db_path: Path, profile_id: str) -> str:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT is_builtin, template_path FROM mapping_profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if row is None:
            return "not_found"
        if row["is_builtin"]:
            return "builtin"
        template_path = Path(row["template_path"]) if row["template_path"] else None
        conn.execute("DELETE FROM mapping_profiles WHERE id = ?", (profile_id,))
        conn.commit()
        if template_path is not None and template_path.exists():
            template_path.unlink(missing_ok=True)
    return "ok"


def clear_session(db_path: Path, uploads_dir: Path) -> None:
    with get_connection(db_path) as conn:
        # Delete all source documents and their files
        conn.execute("DELETE FROM source_documents")
        conn.commit()
        # Delete all uploaded files from disk
        for row in conn.execute("SELECT storage_path FROM uploads").fetchall():
            file_path = Path(row[0])
            if file_path.exists():
                file_path.unlink(missing_ok=True)
        # Delete all uploaded rows
        conn.execute("DELETE FROM uploads")
        conn.commit()


def get_source_document_file(db_path: Path, doc_id: str) -> tuple[Path, str, str] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT sd.file_path, u.mime_type, u.filename
            FROM source_documents sd
            JOIN uploads u ON u.id = sd.upload_id
            WHERE sd.id = ?
            """,
            (doc_id,),
        ).fetchone()
        if row is None:
            return None
        return Path(row["file_path"]), row["mime_type"], row["filename"]
