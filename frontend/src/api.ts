import type { SourceDocument, SourceDocumentUpdate, UploadBatchResponse } from './types';

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed with status ${res.status}`);
  }
  return (await res.json()) as T;
}

export async function listDocuments(): Promise<SourceDocument[]> {
  const res = await fetch('/api/documents');
  return handleJson<SourceDocument[]>(res);
}

export async function submitUploads(files: File[], splitPdf = false): Promise<UploadBatchResponse> {
  const form = new FormData();
  for (const file of files) {
    form.append('files', file);
  }
  form.append('split_pdf', String(splitPdf));
  const res = await fetch('/api/uploads', { method: 'POST', body: form });
  return handleJson<UploadBatchResponse>(res);
}

export async function retryDocument(docId: string): Promise<SourceDocument> {
  const res = await fetch(`/api/documents/${docId}/retry`, { method: 'POST' });
  return handleJson<SourceDocument>(res);
}

export async function updateDocument(docId: string, payload: SourceDocumentUpdate): Promise<SourceDocument> {
  const res = await fetch(`/api/documents/${docId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleJson<SourceDocument>(res);
}
