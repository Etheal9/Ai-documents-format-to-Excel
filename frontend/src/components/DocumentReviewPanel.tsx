import { useEffect, useRef, useState } from 'react';
import { setReviewStatus } from '../api';
import type {
  AuditStatus,
  DocumentHeader,
  DocumentType,
  LineItem,
  ReviewStatus,
  SourceDocument,
  SourceDocumentUpdate,
} from '../types';

interface Props {
  doc: SourceDocument;
  onSave: (docId: string, payload: SourceDocumentUpdate) => Promise<void>;
  onClose: () => void;
}

const AUDIT_BADGE: Record<AuditStatus, string> = {
  passed: 'bg-emerald-100 text-emerald-800',
  warning: 'bg-amber-100 text-amber-800',
  mismatch: 'bg-rose-100 text-rose-800',
};

function parseOptionalNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

export function DocumentReviewPanel({ doc, onSave, onClose }: Props) {
  const [docType, setDocType] = useState<DocumentType>(doc.document_type ?? 'invoice');
  const [header, setHeader] = useState<DocumentHeader>({ ...(doc.header ?? {}) });
  const [lineItems, setLineItems] = useState<Array<Omit<LineItem, 'id' | 'position'>>>(
    doc.line_items.map(({ id: _id, position: _pos, ...rest }) => ({ ...rest }))
  );
  const [zoom, setZoom] = useState(100);
  const [saving, setSaving] = useState(false);
  const [reviewStatus, setReviewStatusLocal] = useState<ReviewStatus>(doc.review_status ?? 'pending');
  const [auditStatus, setAuditStatusLocal] = useState<AuditStatus | null>(doc.audit_status ?? null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const headerRef = useRef(header);
  const lineItemsRef = useRef(lineItems);
  const docTypeRef = useRef(docType);
  headerRef.current = header;
  lineItemsRef.current = lineItems;
  docTypeRef.current = docType;

  const mismatchedSet = new Set(doc.audit_details?.mismatched_line_indices ?? []);
  const fileUrl = `/api/documents/${doc.id}/file`;

  function buildPayload(): SourceDocumentUpdate {
    return {
      document_type: docTypeRef.current,
      header: headerRef.current,
      line_items: lineItemsRef.current,
    };
  }

  async function commitSave() {
    await onSave(doc.id, buildPayload());
  }

  function scheduleSave() {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      debounceRef.current = null;
      void commitSave();
    }, 400);
  }

  function updateHeaderText(key: keyof DocumentHeader, value: string) {
    setHeader((prev) => ({ ...prev, [key]: value || null }));
    scheduleSave();
  }

  function updateHeaderNumber(key: keyof DocumentHeader, value: string) {
    setHeader((prev) => ({ ...prev, [key]: parseOptionalNumber(value) }));
    scheduleSave();
  }

  function updateLine(index: number, patch: Partial<Omit<LineItem, 'id' | 'position'>>) {
    setLineItems((prev) => prev.map((row, idx) => (idx === index ? { ...row, ...patch } : row)));
    scheduleSave();
  }

  function addLine() {
    setLineItems((prev) => [
      ...prev,
      { sku: '', description: '', quantity: 1, unit: 'ea', unit_price: 0, tax_amount: null, line_total: 0 },
    ]);
    scheduleSave();
  }

  function removeLine(index: number) {
    setLineItems((prev) => prev.filter((_, idx) => idx !== index));
    scheduleSave();
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    setSaving(true);
    try {
      await commitSave();
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  useEffect(() => {
    setReviewStatusLocal((doc.review_status ?? 'pending') as ReviewStatus);
    if (doc.audit_status) {
      setAuditStatusLocal(doc.audit_status);
    }
  }, [doc]);

  return (
    <section
      aria-label="Document Review"
      className="rounded-xl border border-slate-300 bg-white p-5 shadow-sm"
    >
      <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Document Review: {doc.filename}
            {doc.page_number != null ? ` (Page ${doc.page_number})` : ''}
          </h2>
          {auditStatus && (
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium uppercase ${AUDIT_BADGE[auditStatus]}`}
            >
              Audit: {auditStatus}
            </span>
          )}
          {doc.audit_details && doc.audit_details.notes.length > 0 && (
            <ul className="mt-1 list-disc pl-5 text-xs text-rose-700">
              {doc.audit_details.notes.map((note, idx) => (
                <li key={idx}>{note}</li>
              ))}
            </ul>
          )}
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
        >
          Close Review
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="flex flex-col rounded-lg border border-slate-200 bg-slate-100 p-3">
          <div className="mb-2 flex items-center justify-between text-xs text-slate-600">
            <span>Original Upload</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(50, z - 25))}
                className="rounded border border-slate-300 bg-white px-2 py-0.5"
              >
                -
              </button>
              <span>{zoom}%</span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(200, z + 25))}
                className="rounded border border-slate-300 bg-white px-2 py-0.5"
              >
                +
              </button>
            </div>
          </div>
          <div className="h-[520px] overflow-auto rounded bg-white">
            {doc.mime_type === 'application/pdf' ? (
              <iframe
                title="Document preview"
                src={fileUrl}
                style={{ width: `${zoom}%`, height: '520px' }}
                className="border-0"
              />
            ) : (
              <img
                title="Document preview"
                alt={doc.filename}
                src={fileUrl}
                style={{ width: `${zoom}%` }}
                className="object-contain"
              />
            )}
          </div>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Document Type</span>
              <select
                aria-label="Document Type"
                value={docType}
                onChange={(e) => setDocType(e.target.value as DocumentType)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              >
                <option value="invoice">Invoice</option>
                <option value="receipt">Receipt</option>
                <option value="purchase_order">Purchase Order</option>
              </select>
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Supplier Name</span>
              <input
                aria-label="Supplier Name"
                value={header.vendor_name ?? ''}
                onChange={(e) => updateHeaderText('vendor_name', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Document Number</span>
              <input
                aria-label="Document Number"
                value={header.document_number ?? ''}
                onChange={(e) => updateHeaderText('document_number', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Currency</span>
              <input
                aria-label="Currency"
                value={header.currency ?? ''}
                onChange={(e) => updateHeaderText('currency', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Issue Date</span>
              <input
                aria-label="Issue Date"
                value={header.issue_date ?? ''}
                onChange={(e) => updateHeaderText('issue_date', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Due Date</span>
              <input
                aria-label="Due Date"
                value={header.due_date ?? ''}
                onChange={(e) => updateHeaderText('due_date', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Subtotal</span>
              <input
                aria-label="Subtotal"
                type="number"
                step="any"
                value={header.subtotal ?? ''}
                onChange={(e) => updateHeaderNumber('subtotal', e.target.value)}
                className={`mt-1 w-full rounded border px-2.5 py-1.5 ${
                  doc.audit_details?.subtotal_mismatch ? 'border-rose-500 bg-rose-50' : 'border-slate-300'
                }`}
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Tax Total</span>
              <input
                aria-label="Tax Total"
                type="number"
                step="any"
                value={header.tax_total ?? ''}
                onChange={(e) => updateHeaderNumber('tax_total', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Shipping</span>
              <input
                aria-label="Shipping"
                type="number"
                step="any"
                value={header.shipping ?? ''}
                onChange={(e) => updateHeaderNumber('shipping', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-600">Discount</span>
              <input
                aria-label="Discount"
                type="number"
                step="any"
                value={header.discount ?? ''}
                onChange={(e) => updateHeaderNumber('discount', e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </label>
            <label className="col-span-2 block">
              <span className="text-xs font-medium text-slate-600">Grand Total</span>
              <input
                aria-label="Grand Total"
                type="number"
                step="any"
                value={header.grand_total ?? ''}
                onChange={(e) => updateHeaderNumber('grand_total', e.target.value)}
                className={`mt-1 w-full rounded border px-2.5 py-1.5 ${
                  doc.audit_details?.grand_total_mismatch ? 'border-rose-500 bg-rose-50' : 'border-slate-300'
                }`}
              />
            </label>
          </div>

          <div className="mb-4">
            <label className="block text-xs font-medium text-slate-600">Review Status</label>
            <select
              aria-label="Review Status"
              value={reviewStatus}
              onChange={async (e) => {
                const next = e.target.value as ReviewStatus;
                setReviewStatusLocal(next);
                try {
                  const updated = await setReviewStatus(doc.id, next);
                  setAuditStatusLocal(updated.audit_status ?? null);
                } catch {
                  // keep local state
                }
              }}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs text-slate-700"
            >
              <option value="pending">pending</option>
              <option value="approved">approved</option>
              <option value="excluded">excluded</option>
            </select>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-700">Line Items ({lineItems.length})</h3>
              <button
                type="button"
                onClick={addLine}
                className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-100"
              >
                + Add Line Item
              </button>
            </div>
            <div className="overflow-x-auto rounded border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="p-2">Description</th>
                    <th className="p-2">Qty</th>
                    <th className="p-2">Unit Price</th>
                    <th className="p-2">Line Total</th>
                    <th className="p-2"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {lineItems.map((item, idx) => (
                    <tr key={idx} className={mismatchedSet.has(idx) ? 'bg-rose-50' : ''}>
                      <td className="p-1.5">
                        <input
                          aria-label={`Line ${idx + 1} Description`}
                          value={item.description}
                          onChange={(e) => updateLine(idx, { description: e.target.value })}
                          className="w-full rounded border border-slate-300 px-2 py-1"
                        />
                      </td>
                      <td className="p-1.5">
                        <input
                          aria-label={`Line ${idx + 1} Quantity`}
                          type="number"
                          step="any"
                          value={item.quantity ?? ''}
                          onChange={(e) => updateLine(idx, { quantity: parseOptionalNumber(e.target.value) })}
                          className="w-20 rounded border border-slate-300 px-2 py-1"
                        />
                      </td>
                      <td className="p-1.5">
                        <input
                          aria-label={`Line ${idx + 1} Unit Price`}
                          type="number"
                          step="any"
                          value={item.unit_price ?? ''}
                          onChange={(e) => updateLine(idx, { unit_price: parseOptionalNumber(e.target.value) })}
                          className="w-24 rounded border border-slate-300 px-2 py-1"
                        />
                      </td>
                      <td className="p-1.5">
                        <input
                          aria-label={`Line ${idx + 1} Line Total`}
                          type="number"
                          step="any"
                          value={item.line_total ?? ''}
                          onChange={(e) => updateLine(idx, { line_total: parseOptionalNumber(e.target.value) })}
                          className="w-24 rounded border border-slate-300 px-2 py-1"
                        />
                      </td>
                      <td className="p-1.5">
                        <button
                          type="button"
                          onClick={() => removeLine(idx)}
                          className="text-rose-600 hover:underline"
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
