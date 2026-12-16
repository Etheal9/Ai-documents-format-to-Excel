import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';
import type { SourceDocument } from '../types';

describe('Ticket 03: Math Audit & Side-by-Side Document Review', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('opens side-by-side Document Review, highlights mismatch, and recalculates Audit Status on save', async () => {
    let doc: SourceDocument = {
      id: 'doc-3',
      upload_id: 'up-3',
      filename: 'acme-inv.pdf',
      mime_type: 'application/pdf',
      page_number: null,
      extraction_status: 'ready',
      error_message: null,
      document_type: 'invoice',
      header: {
        vendor_name: 'Acme Supply',
        document_number: 'INV-301',
        currency: 'USD',
        subtotal: 100,
        tax_total: 10,
        grand_total: 110,
      },
      line_items: [
        {
          id: 'li-1',
          position: 0,
          sku: 'A1',
          description: 'Widget',
          quantity: 8,
          unit: 'ea',
          unit_price: 50,
          line_total: 100,
        },
      ],
      audit_status: 'mismatch',
      audit_details: {
        mismatched_line_indices: [0],
        subtotal_mismatch: false,
        grand_total_mismatch: false,
        notes: ['Line 1: 8.0 × 50.00 = 400.00, extracted 100.00'],
      },
      duplicate_document_ids: ['doc-dup'],
      created_at: '2026-12-16T00:00:00Z',
      updated_at: '2026-12-16T00:00:00Z',
    };

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === '/api/documents') {
          return new Response(JSON.stringify([doc]), { status: 200 });
        }
        if (url === '/api/documents/doc-3' && init?.method === 'PATCH') {
          const body = JSON.parse(String(init.body));
          doc = {
            ...doc,
            document_type: body.document_type,
            header: body.header,
            line_items: body.line_items.map((item: Record<string, unknown>, idx: number) => ({
              id: `li-${idx}`,
              position: idx,
              ...item,
            })),
            audit_status: 'passed',
            audit_details: {
              mismatched_line_indices: [],
              subtotal_mismatch: false,
              grand_total_mismatch: false,
              notes: [],
            },
          };
          return new Response(JSON.stringify(doc), { status: 200 });
        }
        return new Response('Not Found', { status: 404 });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText('mismatch')).toBeInTheDocument();
    expect(screen.getByText(/potential duplicate/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /review/i }));

    // Side-by-side preview + editable fields appear
    expect(screen.getByTitle(/document preview/i)).toBeInTheDocument();
    const qtyInput = screen.getByLabelText(/line 1 quantity/i);
    await user.clear(qtyInput);
    await user.type(qtyInput, '2');

    await user.click(screen.getByRole('button', { name: /save changes/i }));

    await waitFor(() => {
      expect(screen.getByText('passed')).toBeInTheDocument();
    });
  });
});
