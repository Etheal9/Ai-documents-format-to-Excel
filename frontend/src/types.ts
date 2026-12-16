export type DocumentType = 'invoice' | 'receipt' | 'purchase_order';
export type ExtractionStatus = 'queued' | 'processing' | 'ready' | 'failed' | 'unsupported';
export type AuditStatus = 'passed' | 'warning' | 'mismatch';

export interface AuditDetails {
  mismatched_line_indices: number[];
  subtotal_mismatch: boolean;
  grand_total_mismatch: boolean;
  notes: string[];
}

export interface DocumentHeader {
  vendor_name?: string | null;
  vendor_tax_id?: string | null;
  document_number?: string | null;
  issue_date?: string | null;
  due_date?: string | null;
  currency?: string | null;
  payment_terms?: string | null;
  subtotal?: number | null;
  tax_total?: number | null;
  shipping?: number | null;
  discount?: number | null;
  grand_total?: number | null;
}

export interface LineItem {
  id: string;
  position: number;
  sku?: string | null;
  description: string;
  quantity?: number | null;
  unit?: string | null;
  unit_price?: number | null;
  tax_amount?: number | null;
  line_total?: number | null;
}

export interface SourceDocument {
  id: string;
  upload_id: string;
  filename: string;
  mime_type: string;
  page_number: number | null;
  extraction_status: ExtractionStatus;
  error_message: string | null;
  document_type: DocumentType | null;
  header: DocumentHeader | null;
  line_items: LineItem[];
  audit_status?: AuditStatus | null;
  audit_details?: AuditDetails | null;
  duplicate_document_ids?: string[];
  created_at: string;
  updated_at: string;
}

export interface SourceDocumentUpdate {
  document_type: DocumentType;
  header: DocumentHeader;
  line_items: Array<Omit<LineItem, 'id' | 'position'>>;
}

export interface UploadBatchResponse {
  uploads: Array<{
    id: string;
    filename: string;
    mime_type: string;
    content_hash: string;
    split_pdf: boolean;
    created_at: string;
  }>;
  source_documents: SourceDocument[];
  warnings: string[];
}
