import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';
import type { MappingProfile, SourceDocument } from '../types';

describe('Ticket 04: Review Status, Batch Approval & Built-In Excel Export', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('supports Approve all passed, independent Review Status toggle, and built-in Mapping Profile export', async () => {
    let docs: SourceDocument[] = [
      {
        id: 'doc-passed',
        upload_id: 'up-1',
        filename: 'clean.pdf',
        mime_type: 'application/pdf',
        page_number: null,
        extraction_status: 'ready',
        error_message: null,
        document_type: 'invoice',
        header: { vendor_name: 'Clean Co', document_number: 'INV-1', currency: 'USD', grand_total: 100 },
        line_items: [],
        audit_status: 'passed',
        review_status: 'pending',
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
      {
        id: 'doc-mismatch',
        upload_id: 'up-2',
        filename: 'vendor-typo.pdf',
        mime_type: 'application/pdf',
        page_number: null,
        extraction_status: 'ready',
        error_message: null,
        document_type: 'invoice',
        header: { vendor_name: 'Typo Co', document_number: 'EU-2', currency: 'EUR', grand_total: 205 },
        line_items: [],
        audit_status: 'mismatch',
        review_status: 'pending',
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
    ];

    const profiles: MappingProfile[] = [
      {
        id: 'standard-two-sheet',
        name: 'Standard Two-Sheet',
        is_builtin: true,
        template_filename: null,
        sheets: [],
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
      {
        id: 'xero-import',
        name: 'Xero Import',
        is_builtin: true,
        template_filename: null,
        sheets: [],
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
    ];

    let exportedProfileId: string | null = null;
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:mock-xlsx'),
      revokeObjectURL: vi.fn(),
    });

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === '/api/documents') {
          return new Response(JSON.stringify(docs), { status: 200 });
        }
        if (url === '/api/mapping-profiles') {
          return new Response(JSON.stringify(profiles), { status: 200 });
        }
        if (url === '/api/documents/approve-passed' && init?.method === 'POST') {
          docs = docs.map((d) => (d.audit_status === 'passed' ? { ...d, review_status: 'approved' } : d));
          return new Response(JSON.stringify({ approved_count: 1 }), { status: 200 });
        }
        if (url === '/api/documents/doc-mismatch/review' && init?.method === 'PATCH') {
          const body = JSON.parse(String(init.body));
          docs = docs.map((d) => (d.id === 'doc-mismatch' ? { ...d, review_status: body.review_status } : d));
          return new Response(JSON.stringify(docs[1]), { status: 200 });
        }
        if (url === '/api/export' && init?.method === 'POST') {
          const body = JSON.parse(String(init.body));
          exportedProfileId = body.mapping_profile_id;
          return new Response(new Uint8Array([80, 75]), {
            status: 200,
            headers: {
              'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            },
          });
        }
        return new Response('Not Found', { status: 404 });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    const approveAllBtn = await screen.findByRole('button', { name: /approve all passed/i });
    await user.click(approveAllBtn);

    await waitFor(() => {
      expect(screen.getAllByLabelText(/review status/i)[0]).toHaveValue('approved');
    });

    // Explicitly approve mismatch document
    const reviewSelects = screen.getAllByLabelText(/review status/i);
    await user.selectOptions(reviewSelects[1], 'approved');
    await waitFor(() => {
      expect(reviewSelects[1]).toHaveValue('approved');
    });

    // Choose Xero Import and export
    const profileSelect = screen.getByLabelText(/mapping profile/i);
    await user.selectOptions(profileSelect, 'xero-import');
    await user.click(screen.getByRole('button', { name: /export workbook/i }));

    await waitFor(() => {
      expect(exportedProfileId).toBe('xero-import');
    });
  });
});
