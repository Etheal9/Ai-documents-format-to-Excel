import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';
import type { SourceDocument } from '../types';

function makeDoc(overrides: Partial<SourceDocument> = {}): SourceDocument {
  return {
    id: 'doc-1',
    upload_id: 'up-1',
    filename: 'invoice.pdf',
    mime_type: 'application/pdf',
    page_number: null,
    extraction_status: 'queued',
    error_message: null,
    document_type: null,
    header: null,
    line_items: [],
    created_at: '2026-12-16T00:00:00Z',
    updated_at: '2026-12-16T00:00:00Z',
    ...overrides,
  };
}

describe('Ticket 01: Single-Upload Extraction & Live Queue', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('restores existing Source Documents on mount and polls queued upload until ready', async () => {
    let documentsState: SourceDocument[] = [
      makeDoc({
        id: 'doc-existing',
        filename: 'persisted-receipt.png',
        mime_type: 'image/png',
        extraction_status: 'ready',
        document_type: 'receipt',
        header: {
          vendor_name: 'Corner Cafe',
          document_number: 'R-10',
          issue_date: '2026-12-10',
          currency: 'USD',
          grand_total: 14.5,
        },
      }),
    ];
    let pollCount = 0;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/api/documents' && (!init || init.method === undefined || init.method === 'GET')) {
        pollCount += 1;
        if (pollCount >= 2) {
          documentsState = documentsState.map((d) =>
            d.id === 'doc-new'
              ? {
                  ...d,
                  extraction_status: 'ready',
                  document_type: 'invoice',
                  header: {
                    vendor_name: 'Acme Supply',
                    document_number: 'INV-42',
                    currency: 'USD',
                    grand_total: 250.0,
                  },
                }
              : d
          );
        }
        return new Response(JSON.stringify(documentsState), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url === '/api/uploads' && init?.method === 'POST') {
        const created = makeDoc({ id: 'doc-new', filename: 'bill.png', mime_type: 'image/png', extraction_status: 'queued' });
        documentsState = [...documentsState, created];
        return new Response(
          JSON.stringify({ uploads: [], source_documents: [created], warnings: [] }),
          { status: 201, headers: { 'Content-Type': 'application/json' } }
        );
      }
      return new Response('Not Found', { status: 404 });
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText('persisted-receipt.png')).toBeInTheDocument();
    expect(screen.getByText('Corner Cafe')).toBeInTheDocument();

    const fileInput = screen.getByLabelText(/upload files/i);
    const file = new File([new Uint8Array([1, 2, 3])], 'bill.png', { type: 'image/png' });
    await user.upload(fileInput, file);

    await waitFor(() => {
      expect(screen.getByText('bill.png')).toBeInTheDocument();
    });

    await waitFor(
      () => {
        expect(screen.getByText('Acme Supply')).toBeInTheDocument();
        expect(screen.getByText('INV-42')).toBeInTheDocument();
      },
      { timeout: 3000 }
    );
  });

  it('allows retrying a failed Source Document', async () => {
    let doc = makeDoc({
      id: 'doc-fail',
      filename: 'blurry.jpg',
      mime_type: 'image/jpeg',
      extraction_status: 'failed',
      error_message: 'Network timeout',
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/api/documents') {
        return new Response(JSON.stringify([doc]), { status: 200 });
      }
      if (url === '/api/documents/doc-fail/retry' && init?.method === 'POST') {
        doc = { ...doc, extraction_status: 'queued', error_message: null };
        return new Response(JSON.stringify(doc), { status: 200 });
      }
      return new Response('Not Found', { status: 404 });
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText(/network timeout/i)).toBeInTheDocument();
    const retryBtn = screen.getByRole('button', { name: /retry/i });
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByText('queued')).toBeInTheDocument();
    });
  });
});
