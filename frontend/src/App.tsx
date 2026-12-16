import { useCallback, useEffect, useState } from 'react';
import { listDocuments, retryDocument, submitUploads } from './api';
import type { ExtractionStatus, SourceDocument } from './types';

const STATUS_BADGE: Record<ExtractionStatus, string> = {
  queued: 'bg-slate-200 text-slate-700',
  processing: 'bg-blue-100 text-blue-700',
  ready: 'bg-emerald-100 text-emerald-700',
  failed: 'bg-rose-100 text-rose-700',
  unsupported: 'bg-amber-100 text-amber-800',
};

export default function App() {
  const [documents, setDocuments] = useState<SourceDocument[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Source Documents');
    }
  }, []);

  useEffect(() => {
    void refreshDocuments();
  }, [refreshDocuments]);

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

  async function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files ?? []);
    if (selected.length === 0) return;
    setError(null);
    setIsUploading(true);
    try {
      await submitUploads(selected, false);
      await refreshDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setIsUploading(false);
      event.target.value = '';
    }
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

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <h1 className="text-xl font-semibold">AI Document-to-Spreadsheet</h1>
        <p className="text-sm text-slate-500">
          Upload Invoices, Receipts, or Purchase Orders for Structured Extraction.
        </p>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 p-6">
        <section className="rounded-xl border border-dashed border-slate-300 bg-white p-6">
          <label className="block cursor-pointer text-sm font-medium text-slate-700">
            <span>Upload files (PDF, JPG, PNG, WebP)</span>
            <input
              aria-label="Upload files"
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp"
              onChange={handleFileChange}
              disabled={isUploading}
              className="mt-2 block w-full text-sm text-slate-600 file:mr-4 file:rounded-md file:border-0 file:bg-slate-900 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-slate-700"
            />
          </label>
          {error && (
            <div role="alert" className="mt-3 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-200 px-5 py-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
              Source Documents ({documents.length})
            </h2>
          </div>

          {documents.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No Source Documents queued yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {documents.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between gap-4 px-5 py-3">
                  <div>
                    <div className="font-medium text-slate-900">{doc.filename}</div>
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
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_BADGE[doc.extraction_status]}`}
                    >
                      {doc.extraction_status}
                    </span>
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
      </main>
    </div>
  );
}
