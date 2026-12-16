import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';

describe('Ticket 02: Batch Uploads, Duplicate Warning & Binary PDF Splitting', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('submits multiple files with Split PDF by Page enabled and displays duplicate upload warning', async () => {
    let submittedSplitFlag: string | null = null;
    const docsState = [
      {
        id: 'doc-p1',
        upload_id: 'up-1',
        filename: 'bundle.pdf',
        mime_type: 'application/pdf',
        page_number: 1,
        extraction_status: 'queued',
        error_message: null,
        document_type: null,
        header: null,
        line_items: [],
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
      {
        id: 'doc-p2',
        upload_id: 'up-1',
        filename: 'bundle.pdf',
        mime_type: 'application/pdf',
        page_number: 2,
        extraction_status: 'queued',
        error_message: null,
        document_type: null,
        header: null,
        line_items: [],
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
    ];

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === '/api/documents') {
          return new Response(JSON.stringify(docsState), { status: 200 });
        }
        if (url === '/api/uploads' && init?.method === 'POST') {
          const form = init.body as FormData;
          submittedSplitFlag = String(form.get('split_pdf'));
          return new Response(
            JSON.stringify({
              uploads: [],
              source_documents: docsState,
              warnings: ['Skipped duplicate Upload "dup.png" (identical file already in workspace).'],
            }),
            { status: 201 }
          );
        }
        return new Response('Not Found', { status: 404 });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    const splitToggle = await screen.findByLabelText(/split pdf by page/i);
    expect(splitToggle).not.toBeChecked();
    await user.click(splitToggle);
    expect(splitToggle).toBeChecked();

    const fileInput = screen.getByLabelText(/upload files/i);
    await user.upload(fileInput, [
      new File([new Uint8Array([1, 2])], 'bundle.pdf', { type: 'application/pdf' }),
      new File([new Uint8Array([3, 4])], 'dup.png', { type: 'image/png' }),
    ]);

    await waitFor(() => {
      expect(submittedSplitFlag).toBe('true');
      expect(screen.getByText(/skipped duplicate upload "dup\.png"/i)).toBeInTheDocument();
      expect(screen.getByText(/page 1/i)).toBeInTheDocument();
      expect(screen.getByText(/page 2/i)).toBeInTheDocument();
    });
  });
});
