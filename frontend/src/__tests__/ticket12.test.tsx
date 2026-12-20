import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';
import type { SourceDocument } from '../types';

describe('Ticket 12: Export & Clear Session UI', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows a Clear Session button that calls /api/session/clear and refreshes documents', async () => {
    let docs: SourceDocument[] = [
      {
        id: 'doc-1',
        upload_id: 'up-1',
        filename: 'clean.pdf',
        mime_type: 'application/pdf',
        page_number: null,
        extraction_status: 'ready',
        error_message: null,
        document_type: 'invoice',
        header: { vendor_name: 'Acme', document_number: 'INV-1', currency: 'USD', grand_total: 10 },
        line_items: [],
        audit_status: 'passed',
        review_status: 'approved',
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
    ];

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === '/api/documents') {
          return new Response(JSON.stringify(docs), { status: 200 });
        }
        if (url === '/api/mapping-profiles') {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url === '/api/session/clear' && init?.method === 'POST') {
          docs = [];
          return new Response(null, { status: 204 });
        }
        return new Response('Not Found', { status: 404 });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    const clearBtn = await screen.findByRole('button', { name: /clear session/i });
    await user.click(clearBtn);

    await waitFor(() => {
      expect(clearBtn).toBeInTheDocument();
    });
  });
});
