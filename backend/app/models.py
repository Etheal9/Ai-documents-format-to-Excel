from enum import StrEnum
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field


class DocumentType(StrEnum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    PURCHASE_ORDER = "purchase_order"


class ExtractionStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    UNSUPPORTED = "unsupported"


class AuditStatus(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    MISMATCH = "mismatch"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    EXCLUDED = "excluded"


class RowGranularity(StrEnum):
    DOCUMENT = "document"
    LINE_ITEM = "line_item"


class AuditDetails(BaseModel):
    mismatched_line_indices: list[int] = Field(default_factory=list)
    subtotal_mismatch: bool = False
    grand_total_mismatch: bool = False
    notes: list[str] = Field(default_factory=list)


class DocumentHeader(BaseModel):
    vendor_name: str | None = None
    vendor_tax_id: str | None = None
    document_number: str | None = None
    issue_date: str | None = None
    due_date: str | None = None
    currency: str | None = None
    payment_terms: str | None = None
    subtotal: float | None = None
    tax_total: float | None = None
    shipping: float | None = None
    discount: float | None = None
    grand_total: float | None = None


class LineItemInput(BaseModel):
    sku: str | None = None
    description: str = ""
    quantity: float | None = None
    unit: str | None = None
    unit_price: float | None = None
    tax_amount: float | None = None
    line_total: float | None = None


class LineItem(LineItemInput):
    id: str
    position: int


class ExtractedDocumentPayload(BaseModel):
    document_type: DocumentType
    header: DocumentHeader
    line_items: list[LineItemInput] = Field(default_factory=list)


class UploadResponse(BaseModel):
    id: str
    filename: str
    mime_type: str
    content_hash: str
    split_pdf: bool
    created_at: str


class SourceDocumentUpdate(BaseModel):
    document_type: DocumentType
    header: DocumentHeader
    line_items: list[LineItemInput] = Field(default_factory=list)


class SourceDocumentResponse(BaseModel):
    id: str
    upload_id: str
    filename: str
    mime_type: str
    page_number: int | None = None
    extraction_status: ExtractionStatus
    error_message: str | None = None
    document_type: DocumentType | None = None
    header: DocumentHeader | None = None
    line_items: list[LineItem] = Field(default_factory=list)
    audit_status: AuditStatus | None = None
    audit_details: AuditDetails | None = None
    review_status: ReviewStatus = ReviewStatus.PENDING
    duplicate_document_ids: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class ReviewStatusUpdate(BaseModel):
    review_status: ReviewStatus


class ApprovePassedResponse(BaseModel):
    approved_count: int


class ColumnMapping(BaseModel):
    header_name: str
    source_kind: Literal["header", "line_item", "static"]
    source_field: str | None = None
    static_value: str | None = None


class SheetMapping(BaseModel):
    name: str
    row_granularity: RowGranularity
    header_row: int = 1
    columns: list[ColumnMapping]


class MappingProfileInput(BaseModel):
    name: str = Field(min_length=1)
    sheets: list[SheetMapping] = Field(min_length=1)


class MappingProfileResponse(BaseModel):
    id: str
    name: str
    is_builtin: bool = False
    template_filename: str | None = None
    template_path: Path | None = None
    sheets: list[SheetMapping]
    created_at: str
    updated_at: str


class ExportRequest(BaseModel):
    mapping_profile_id: str


class UploadBatchResponse(BaseModel):
    uploads: list[UploadResponse]
    source_documents: list[SourceDocumentResponse]
    warnings: list[str] = Field(default_factory=list)
