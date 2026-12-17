import { useState } from 'react';
import type {
  ColumnMapping,
  MappingProfile,
  MappingProfileInput,
  RowGranularity,
  SheetMapping,
} from '../types';

interface Props {
  initialProfile?: MappingProfile | null;
  isEditingExisting: boolean;
  onSave: (payload: MappingProfileInput, existingId?: string) => Promise<void>;
  onDelete?: (profileId: string) => Promise<void>;
  onClose: () => void;
}

const HEADER_FIELDS = [
  'document_type',
  'vendor_name',
  'vendor_tax_id',
  'document_number',
  'issue_date',
  'due_date',
  'currency',
  'payment_terms',
  'subtotal',
  'tax_total',
  'shipping',
  'discount',
  'grand_total',
];

const LINE_ITEM_FIELDS = ['sku', 'description', 'quantity', 'unit', 'unit_price', 'tax_amount', 'line_total'];

function defaultSheets(initial?: MappingProfile | null): SheetMapping[] {
  if (initial && initial.sheets.length > 0) {
    return initial.sheets.map((s) => ({
      ...s,
      columns: s.columns.map((c) => ({ ...c })),
    }));
  }
  return [
    {
      name: 'Export',
      row_granularity: 'document',
      header_row: 1,
      columns: [{ header_name: 'Supplier Name', source_kind: 'header', source_field: 'vendor_name' }],
    },
  ];
}

export function MappingProfileBuilder({
  initialProfile,
  isEditingExisting,
  onSave,
  onDelete,
  onClose,
}: Props) {
  const [name, setName] = useState(
    isEditingExisting && initialProfile
      ? initialProfile.name
      : initialProfile
      ? `${initialProfile.name} (Custom)`
      : 'Custom Profile'
  );
  const [sheets, setSheets] = useState<SheetMapping[]>(() => defaultSheets(initialProfile));
  const [saving, setSaving] = useState(false);

  function updateSheet(sheetIdx: number, patch: Partial<SheetMapping>) {
    setSheets((prev) => prev.map((s, idx) => (idx === sheetIdx ? { ...s, ...patch } : s)));
  }

  function addSheet() {
    setSheets((prev) => [
      ...prev,
      {
        name: `Sheet ${prev.length + 1}`,
        row_granularity: 'line_item',
        header_row: 1,
        columns: [{ header_name: 'Description', source_kind: 'line_item', source_field: 'description' }],
      },
    ]);
  }

  function addColumn(sheetIdx: number) {
    setSheets((prev) =>
      prev.map((s, idx) =>
        idx === sheetIdx
          ? {
              ...s,
              columns: [
                ...s.columns,
                { header_name: 'New Column', source_kind: 'header', source_field: 'document_number' },
              ],
            }
          : s
      )
    );
  }

  function updateColumn(sheetIdx: number, colIdx: number, patch: Partial<ColumnMapping>) {
    setSheets((prev) =>
      prev.map((s, sIdx) =>
        sIdx === sheetIdx
          ? {
              ...s,
              columns: s.columns.map((c, cIdx) => (cIdx === colIdx ? { ...c, ...patch } : c)),
            }
          : s
      )
    );
  }

  function moveColumn(sheetIdx: number, colIdx: number, direction: -1 | 1) {
    setSheets((prev) =>
      prev.map((s, sIdx) => {
        if (sIdx !== sheetIdx) return s;
        const target = colIdx + direction;
        if (target < 0 || target >= s.columns.length) return s;
        const next = [...s.columns];
        const [item] = next.splice(colIdx, 1);
        next.splice(target, 0, item);
        return { ...s, columns: next };
      })
    );
  }

  function removeColumn(sheetIdx: number, colIdx: number) {
    setSheets((prev) =>
      prev.map((s, sIdx) =>
        sIdx === sheetIdx ? { ...s, columns: s.columns.filter((_, cIdx) => cIdx !== colIdx) } : s
      )
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await onSave(
        { name, sheets },
        isEditingExisting && initialProfile ? initialProfile.id : undefined
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section
      aria-label="Mapping Profile Builder"
      className="rounded-xl border border-slate-300 bg-white p-5 shadow-sm"
    >
      <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
        <h2 className="text-lg font-semibold text-slate-900">
          {isEditingExisting ? 'Edit Mapping Profile' : 'New Mapping Profile'}
        </h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md border border-slate-300 px-3 py-1 text-xs text-slate-700 hover:bg-slate-100"
        >
          Close Builder
        </button>
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <label className="block flex-1 text-sm">
            <span className="text-xs font-medium text-slate-600">Profile Name</span>
            <input
              aria-label="Profile Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              required
            />
          </label>
          <button
            type="button"
            onClick={addSheet}
            className="rounded border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100"
          >
            + Add Sheet
          </button>
        </div>

        {sheets.map((sheet, sheetIdx) => (
          <div key={sheetIdx} className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-wrap items-end gap-3">
              <label className="text-xs">
                <span className="font-medium text-slate-600">Sheet Name</span>
                <input
                  aria-label="Sheet Name"
                  value={sheet.name}
                  onChange={(e) => updateSheet(sheetIdx, { name: e.target.value })}
                  className="mt-1 block rounded border border-slate-300 bg-white px-2.5 py-1"
                />
              </label>

              <label className="text-xs">
                <span className="font-medium text-slate-600">Row Granularity</span>
                <select
                  aria-label="Row Granularity"
                  value={sheet.row_granularity}
                  onChange={(e) =>
                    updateSheet(sheetIdx, { row_granularity: e.target.value as RowGranularity })
                  }
                  className="mt-1 block rounded border border-slate-300 bg-white px-2.5 py-1"
                >
                  <option value="document">One row per Source Document</option>
                  <option value="line_item">One row per Line Item</option>
                </select>
              </label>

              <button
                type="button"
                onClick={() => addColumn(sheetIdx)}
                className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium hover:bg-slate-100"
              >
                + Add Column
              </button>
            </div>

            <div className="space-y-2">
              {sheet.columns.map((col, colIdx) => (
                <div key={colIdx} className="flex flex-wrap items-center gap-2 rounded bg-white p-2">
                  <input
                    aria-label="Column Header"
                    value={col.header_name}
                    onChange={(e) => updateColumn(sheetIdx, colIdx, { header_name: e.target.value })}
                    placeholder="Column Header"
                    className="w-40 rounded border border-slate-300 px-2 py-1 text-xs"
                  />

                  <select
                    aria-label="Column Source Kind"
                    value={col.source_kind}
                    onChange={(e) => {
                      const kind = e.target.value as ColumnMapping['source_kind'];
                      updateColumn(sheetIdx, colIdx, {
                        source_kind: kind,
                        source_field:
                          kind === 'header'
                            ? HEADER_FIELDS[0]
                            : kind === 'line_item'
                            ? LINE_ITEM_FIELDS[0]
                            : null,
                        static_value: kind === 'static' ? col.static_value ?? '' : null,
                      });
                    }}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    <option value="header">Document Header</option>
                    <option value="line_item">Line Item</option>
                    <option value="static">Static Value</option>
                  </select>

                  {col.source_kind === 'static' ? (
                    <input
                      aria-label="Static Value"
                      value={col.static_value ?? ''}
                      onChange={(e) => updateColumn(sheetIdx, colIdx, { static_value: e.target.value })}
                      placeholder="Fixed text or formula"
                      className="w-40 rounded border border-slate-300 px-2 py-1 text-xs"
                    />
                  ) : (
                    <select
                      aria-label="Source Field"
                      value={col.source_field ?? ''}
                      onChange={(e) => updateColumn(sheetIdx, colIdx, { source_field: e.target.value })}
                      className="rounded border border-slate-300 px-2 py-1 text-xs"
                    >
                      {(col.source_kind === 'header' ? HEADER_FIELDS : LINE_ITEM_FIELDS).map((field) => (
                        <option key={field} value={field}>
                          {field}
                        </option>
                      ))}
                    </select>
                  )}

                  <button
                    type="button"
                    onClick={() => moveColumn(sheetIdx, colIdx, -1)}
                    className="rounded border border-slate-200 px-2 py-0.5 text-xs hover:bg-slate-100"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    onClick={() => moveColumn(sheetIdx, colIdx, 1)}
                    className="rounded border border-slate-200 px-2 py-0.5 text-xs hover:bg-slate-100"
                  >
                    ↓
                  </button>
                  <button
                    type="button"
                    onClick={() => removeColumn(sheetIdx, colIdx)}
                    className="text-xs text-rose-600 hover:underline"
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))}

        <div className="flex items-center justify-between">
          {isEditingExisting && initialProfile && onDelete ? (
            <button
              type="button"
              onClick={() => void onDelete(initialProfile.id)}
              className="rounded border border-rose-300 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
            >
              Delete Profile
            </button>
          ) : (
            <span />
          )}

          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-700 disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save Mapping Profile'}
          </button>
        </div>
      </form>
    </section>
  );
}
