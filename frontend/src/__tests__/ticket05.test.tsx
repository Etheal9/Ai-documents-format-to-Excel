import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import App from '../App';
import type { MappingProfile } from '../types';

describe('Ticket 05: Visual Mapping Profile Builder & Static Values', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('allows creating a custom Mapping Profile with Static Value and Row Granularity', async () => {
    let profiles: MappingProfile[] = [
      {
        id: 'standard-two-sheet',
        name: 'Standard Two-Sheet',
        is_builtin: true,
        template_filename: null,
        sheets: [
          {
            name: 'Summary',
            row_granularity: 'document',
            header_row: 1,
            columns: [{ header_name: 'Supplier Name', source_kind: 'header', source_field: 'vendor_name' }],
          },
        ],
        created_at: '2026-12-16T00:00:00Z',
        updated_at: '2026-12-16T00:00:00Z',
      },
    ];

    let savedBody: Record<string, unknown> | null = null;

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === '/api/documents') {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url === '/api/mapping-profiles' && (!init || init.method === undefined || init.method === 'GET')) {
          return new Response(JSON.stringify(profiles), { status: 200 });
        }
        if (url === '/api/mapping-profiles' && init?.method === 'POST') {
          savedBody = JSON.parse(String(init.body));
          const created: MappingProfile = {
            id: 'custom-1',
            name: String(savedBody?.name),
            is_builtin: false,
            template_filename: null,
            sheets: (savedBody?.sheets as MappingProfile['sheets']) ?? [],
            created_at: '2026-12-16T00:00:00Z',
            updated_at: '2026-12-16T00:00:00Z',
          };
          profiles = [...profiles, created];
          return new Response(JSON.stringify(created), { status: 201 });
        }
        return new Response('Not Found', { status: 404 });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    const customizeBtn = await screen.findByRole('button', { name: /new mapping profile/i });
    await user.click(customizeBtn);

    const nameInput = screen.getByLabelText(/profile name/i);
    await user.clear(nameInput);
    await user.type(nameInput, 'Monthly AP');

    await user.click(screen.getByRole('button', { name: /\+ add column/i }));
    const headerInputs = screen.getAllByLabelText(/column header/i);
    const lastHeader = headerInputs[headerInputs.length - 1];
    await user.clear(lastHeader);
    await user.type(lastHeader, 'GL Code');

    const sourceKinds = screen.getAllByLabelText(/column source kind/i);
    await user.selectOptions(sourceKinds[sourceKinds.length - 1], 'static');

    const staticInput = screen.getByLabelText(/static value/i);
    await user.type(staticInput, '5010');

    await user.click(screen.getByRole('button', { name: /save mapping profile/i }));

    await waitFor(() => {
      expect(savedBody).not.toBeNull();
      expect(savedBody?.name).toBe('Monthly AP');
      expect(screen.getByRole('option', { name: 'Monthly AP' })).toBeInTheDocument();
    });
  });
});
