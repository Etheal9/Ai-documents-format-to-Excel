import type {
  MappingProfile,
  MappingProfileInput,
  ReviewStatus,
  SourceDocument,
  SourceDocumentUpdate,
  UploadBatchResponse,
} from './types';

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

export async function setReviewStatus(docId: string, reviewStatus: ReviewStatus): Promise<SourceDocument> {
  const res = await fetch(`/api/documents/${docId}/review`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ review_status: reviewStatus }),
  });
  return handleJson<SourceDocument>(res);
}

export async function approveAllPassed(): Promise<{ approved_count: number }> {
  const res = await fetch('/api/documents/approve-passed', { method: 'POST' });
  return handleJson<{ approved_count: number }>(res);
}

export async function listMappingProfiles(): Promise<MappingProfile[]> {
  const res = await fetch('/api/mapping-profiles');
  return handleJson<MappingProfile[]>(res);
}

export async function createMappingProfile(payload: MappingProfileInput): Promise<MappingProfile> {
  const res = await fetch('/api/mapping-profiles', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleJson<MappingProfile>(res);
}

export async function updateMappingProfile(
  profileId: string,
  payload: MappingProfileInput
): Promise<MappingProfile> {
  const res = await fetch(`/api/mapping-profiles/${profileId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleJson<MappingProfile>(res);
}

export async function deleteMappingProfile(profileId: string): Promise<void> {
  const res = await fetch(`/api/mapping-profiles/${profileId}`, { method: 'DELETE' });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Delete failed with status ${res.status}`);
  }
}

export async function exportWorkbook(mappingProfileId: string): Promise<Blob> {
  const res = await fetch('/api/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mapping_profile_id: mappingProfileId }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Export failed with status ${res.status}`);
  }
  return res.blob();
}

export async function clearSession(): Promise<void> {
  const res = await fetch('/api/session/clear', { method: 'POST' });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Clear Session failed with status ${res.status}`);
  }
}
