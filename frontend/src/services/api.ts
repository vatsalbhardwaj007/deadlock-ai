import { API_BASE_URL } from '../config/constants';
import type { ChapterInfo, DocumentInfo, HealthInfo, IngestionStatus } from '../types/chat';

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep generic message
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthInfo> {
  return fetchJson<HealthInfo>('/api/health');
}

export function fetchDocumentInfo(): Promise<DocumentInfo> {
  return fetchJson<DocumentInfo>('/api/document');
}

export function fetchChapters(): Promise<ChapterInfo[]> {
  return fetchJson<ChapterInfo[]>('/api/chapters');
}

export function fetchIngestionStatus(): Promise<IngestionStatus> {
  return fetchJson<IngestionStatus>('/api/ingest/status');
}

export function triggerIngestion(forceRebuild = false): Promise<IngestionStatus> {
  return fetchJson<IngestionStatus>(`/api/ingest?force_rebuild=${String(forceRebuild)}`, {
    method: 'POST',
    body: JSON.stringify({ force_rebuild: forceRebuild }),
  });
}

export function deleteServerConversation(conversationId: string): Promise<{ status: string }> {
  return fetchJson<{ status: string }>(`/api/conversations/${encodeURIComponent(conversationId)}`, {
    method: 'DELETE',
  });
}
