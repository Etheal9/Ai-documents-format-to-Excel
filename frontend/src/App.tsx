import { useCallback, useEffect, useState } from 'react';
import {
  approveAllPassed,
  clearSession,
  createMappingProfile,
  deleteMappingProfile,
  exportWorkbook,
  listDocuments,
  listMappingProfiles,
  retryDocument,
  setReviewStatus,
  submitUploads,
  updateDocument,
  updateMappingProfile,
} from './api';
import { DocumentReviewPanel } from './components/DocumentReviewPanel';
import { MappingProfileBuilder } from './components/MappingProfileBuilder';
import type {
  AuditStatus,
  ExtractionStatus,
  MappingProfile,
  MappingProfileInput,
  ReviewStatus,
  SourceDocument,
  SourceDocumentUpdate,
} from './types';

const STATUS_BADGE: Record<ExtractionStatus, string> = {
  queued: 'bg-slate-200 text-slate-700',
  processing: 'bg-blue-100 text-blue-700',
  ready: 'bg-emerald-100 text-emerald-700',
  failed: 'bg-rose-100 text-rose-700',
  unsupported: 'bg-amber-100 text-amber-800',
};

const AUDIT_BADGE: Record<AuditStatus, string> = {
  passed: 'bg-emerald-100 text-emerald-800',
  warning: 'bg-amber-100 text-amber-800',
  mismatch: 'bg-rose-100 text-rose-800',
};

export default function App() {
  const [documents, setDocuments] = useState<SourceDocument[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [splitPdf, setSplitPdf] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [reviewingDocId, setReviewingDocId] = useState<string | null>(null);
  const [profiles, setProfiles] = useState<MappingProfile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('');
  const [builderMode, setBuilderMode] = useState<'closed' | 'create' | 'edit'>('closed');

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Source Documents');
    }
  }, []);

  const refreshProfiles = useCallback(async () => {
    try {
      const data = await listMappingProfiles();
      setProfiles(data);
      setSelectedProfileId((prev) => prev || data[0]?.id || '');
    } catch {
      // Keep UI usable if profiles endpoint is absent in minimal mocks
    }
  }, []);

  useEffect(() => {
    void refreshDocuments();
    void refreshProfiles();
  }, [refreshDocuments, refreshProfiles]);

  const hasPendingExtraction = documents.some(
    (d) => d.extraction_status === 'queued' || d.extraction_status === 'processing'
  );

  useEffect(() => {
    if (!hasPendingExtraction) return;
    const timer = setInterval(() => {
      void refreshDocuments();
    }, 300);
    return () => clearInterval(timer);
  }, [hasPendingExtraction, refreshDocuments]);

  async function processSelectedFiles(selected: File[]) {
    if (selected.length === 0) return;
    setError(null);
    setWarnings([]);
    setIsUploading(true);
    try {
      const res = await submitUploads(selected, splitPdf);
      setWarnings(res.warnings);
      await refreshDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  }

  async function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files ?? []);
    await processSelectedFiles(selected);
    event.target.value = '';
  }

  async function handleDrop(event: React.DragEvent<HTMLElement>) {
    event.preventDefault();
    setIsDragging(false);
    const dropped = Array.from(event.dataTransfer.files ?? []);
    await processSelectedFiles(dropped);
  }

  async function handleRetry(docId: string) {
    setError(null);
    try {
      await retryDocument(docId);
      await refreshDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed');
    }
  }

  async function handleSaveReview(docId: string, payload: SourceDocumentUpdate) {
    setError(null);
    try {
      const updated = await updateDocument(docId, payload);
      setDocuments((prev) => prev.map((d) => (d.id === docId ? updated : d)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save changes');
    }
  }

  async function handleReviewStatusChange(docId: string, status: ReviewStatus) {
    setError(null);
    try {
      const updated = await setReviewStatus(docId, status);
      setDocuments((prev) => prev.map((d) => (d.id === docId ? updated : d)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update Review Status');
    }
  }

  async function handleApproveAllPassed() {
    setError(null);
    try {
      await approveAllPassed();
      await refreshDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to approve passed documents');
    }
  }

  async function handleExport() {
    if (!selectedProfileId) return;
    setError(null);
    try {
      const blob = await exportWorkbook(selectedProfileId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'exported-workbook.xlsx';
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed');
    }
  }

  async function handleClearSession() {
    setError(null);
    try {
      await clearSession();
      await refreshDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Clear Session failed');
    }
  }

  const approvedCount = documents.filter((d) => d.review_status === 'approved').length;
  const reviewingDoc = documents.find((d) => d.id === reviewingDocId) ?? null;
  const selectedProfile = profiles.find((p) => p.id === selectedProfileId) ?? null;

  async function handleSaveProfile(payload: MappingProfileInput, existingId?: string) {
    setError(null);
    try {
      const saved = existingId
        ? await updateMappingProfile(existingId, payload)
        : await createMappingProfile(payload);
      await refreshProfiles();
      setSelectedProfileId(saved.id);
      setBuilderMode('closed');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save Mapping Profile');
    }
  }

  async function handleDeleteProfile(profileId: string) {
    setError(null);
    try {
      await deleteMappingProfile(profileId);
      setSelectedProfileId('');
      setBuilderMode('closed');
      await refreshProfiles();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete Mapping Profile');
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <h1 className="text-xl font-semibold">AI Document-to-Spreadsheet</h1>
        <p className="text-sm text-slate-500">
          Upload Invoices, Receipts, or Purchase Orders for Structured Extraction.
        </p>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 p-6">
        <section
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => void handleDrop(e)}
          className={`rounded-xl border border-dashed bg-white p-6 transition-colors ${
            isDragging ? 'border-slate-900 bg-slate-100' : 'border-slate-300'
          }`}
        >
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <label className="block cursor-pointer text-sm font-medium text-slate-700">
              <span>Upload files (PDF, JPG, PNG, WebP)</span>
              <input
                aria-label="Upload files"
                type="file"
                multiple
                accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp"
                onChange={(e) => void handleFileChange(e)}
                disabled={isUploading}
                className="mt-2 block w-full text-sm text-slate-600 file:mr-4 file:rounded-md file:border-0 file:bg-slate-900 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-slate-700"
              />
            </label>

            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={splitPdf}
                onChange={(e) => setSplitPdf(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300"
              />
              <span>Split PDF by Page</span>
            </label>
          </div>

          {warnings.length > 0 && (
            <div role="status" className="mt-3 space-y-1 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
              {warnings.map((w, i) => (
                <div key={i}>{w}</div>
              ))}
            </div>
          )}

          {error && (
            <div role="alert" className="mt-3 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
              Source Documents ({documents.length})
            </h2>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void handleApproveAllPassed()}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Approve all passed
              </button>

              {profiles.length > 0 && (
                <>
                  <select
                    aria-label="Mapping Profile"
                    value={selectedProfileId}
                    onChange={(e) => setSelectedProfileId(e.target.value)}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
                  >
                    {profiles.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => setBuilderMode('create')}
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    New Mapping Profile
                  </button>
                  {selectedProfile && !selectedProfile.is_builtin && (
                    <button
                      type="button"
                      onClick={() => setBuilderMode('edit')}
                      className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      Edit Profile
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={approvedCount === 0 || !selectedProfileId}
                    onClick={() => void handleExport()}
                    className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700 disabled:opacity-40"
                  >
                    Export Workbook ({approvedCount})
                  </button>

                </>
              )}
              <button
                type="button"
                onClick={() => void handleClearSession()}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Clear Session
              </button>
            </div>
          </div>

          {documents.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No Source Documents queued yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {documents.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between gap-4 px-5 py-3">
                  <div>
                    <div className="flex items-center gap-2 font-medium text-slate-900">
                      <span>{doc.filename}</span>
                      {doc.page_number != null && (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">
                          Page {doc.page_number}
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                      {doc.document_type && <span className="uppercase">{doc.document_type}</span>}
                      {doc.header?.vendor_name && <span>{doc.header.vendor_name}</span>}
                      {doc.header?.document_number && <span>{doc.header.document_number}</span>}
                      {doc.header?.grand_total != null && (
                        <span>
                          {doc.header.currency ?? ''} {doc.header.grand_total.toFixed(2)}
                        </span>
                      )}
                      {doc.error_message && <span className="text-rose-600">{doc.error_message}</span>}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {(doc.duplicate_document_ids?.length ?? 0) > 0 && (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                        Potential duplicate
                      </span>
                    )}
                    {doc.audit_status && (
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${AUDIT_BADGE[doc.audit_status]}`}
                      >
                        {doc.audit_status}
                      </span>
                    )}
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_BADGE[doc.extraction_status]}`}
                    >
                      {doc.extraction_status}
                    </span>
                    {doc.extraction_status === 'ready' && (
                      <>
                        <select
                          aria-label="Review Status"
                          value={doc.review_status ?? 'pending'}
                          onChange={(e) =>
                            void handleReviewStatusChange(doc.id, e.target.value as ReviewStatus)
                          }
                          className="rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-700"
                        >
                          <option value="pending">pending</option>
                          <option value="approved">approved</option>
                          <option value="excluded">excluded</option>
                        </select>
                        <button
                          type="button"
                          onClick={() => setReviewingDocId(doc.id)}
                          className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          Review
                        </button>
                      </>
                    )}
                    {doc.extraction_status === 'failed' && (
                      <button
                        type="button"
                        onClick={() => void handleRetry(doc.id)}
                        className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        Retry
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {builderMode !== 'closed' && (
          <MappingProfileBuilder
            key={`${builderMode}-${selectedProfile?.id ?? 'new'}`}
            initialProfile={selectedProfile}
            isEditingExisting={builderMode === 'edit'}
            onSave={handleSaveProfile}
            onDelete={handleDeleteProfile}
            onClose={() => setBuilderMode('closed')}
          />
        )}

        {reviewingDoc && (
          <DocumentReviewPanel
            key={reviewingDoc.id}
            doc={reviewingDoc}
            onSave={handleSaveReview}
            onClose={() => setReviewingDocId(null)}
          />
        )}
      </main>
    </div>
  );
}
