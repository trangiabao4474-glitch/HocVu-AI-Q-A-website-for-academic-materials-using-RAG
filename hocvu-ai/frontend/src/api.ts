import type {
  EvaluationReport,
  QueryResponse,
  RetrievalMethod,
  SessionStateResponse,
} from '@shared/types';

const SESSION_STORAGE_KEY = 'hocvu_ai_session_id';

function createSession() {
  const id = 'sess-' + Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, '0')).join('');
  try {
    const existing = localStorage.getItem(SESSION_STORAGE_KEY);
    if (existing) return { id: existing, isNew: false };
    localStorage.setItem(SESSION_STORAGE_KEY, id);
  } catch {
    // Storage may be blocked. Keep one ID for the lifetime of the page.
  }
  return { id, isNew: true };
}

export const session = createSession();
export class EmptySessionError extends Error {}

async function handleJsonResponse<T>(res: Response): Promise<T> {
  const data = await res.json().catch(() => null);
  if (!data || typeof data !== 'object') throw new Error('Không đọc được phản hồi từ máy chủ. Vui lòng thử lại.');
  if (data.code === 'EMPTY_SESSION') throw new EmptySessionError(data.error);
  if (!res.ok) {
    throw new Error(data.error || `Yêu cầu thất bại (HTTP ${res.status})`);
  }
  return data;
}

export async function fetchSessionState(sessionId: string): Promise<SessionStateResponse> {
  const res = await fetch(`/api/session?sessionId=${encodeURIComponent(sessionId)}`, {
    headers: { 'x-session-id': sessionId },
  });
  return handleJsonResponse<SessionStateResponse>(res);
}

export async function activateSampleDocuments(sessionId: string, onlyIfEmpty = false): Promise<SessionStateResponse> {
  const res = await fetch('/api/session/sample', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-session-id': sessionId,
    },
    body: JSON.stringify({ sessionId, onlyIfEmpty }),
  });
  return handleJsonResponse<SessionStateResponse>(res);
}

export async function clearSessionDocuments(sessionId: string): Promise<SessionStateResponse> {
  const res = await fetch('/api/session', {
    method: 'DELETE',
    headers: { 'x-session-id': sessionId },
  });
  return handleJsonResponse<SessionStateResponse>(res);
}

export async function removeSessionDocument(
  sessionId: string,
  docId: string
): Promise<SessionStateResponse> {
  const res = await fetch(`/api/session/documents/${encodeURIComponent(docId)}`, {
    method: 'DELETE',
    headers: { 'x-session-id': sessionId },
  });
  return handleJsonResponse<SessionStateResponse>(res);
}

export async function uploadPdfDocuments(
  sessionId: string,
  files: File[]
): Promise<SessionStateResponse> {
  const formData = new FormData();
  for (const file of files) formData.append('file', file);

  const res = await fetch('/api/upload', {
    method: 'POST',
    headers: { 'x-session-id': sessionId },
    body: formData,
  });
  const result = await handleJsonResponse<{ session: SessionStateResponse }>(res);
  return result.session;
}

export async function askQuestion(
  sessionId: string,
  question: string,
  method: RetrievalMethod
): Promise<QueryResponse> {
  const res = await fetch('/api/query', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-session-id': sessionId,
    },
    body: JSON.stringify({ sessionId, question, method }),
  });
  return handleJsonResponse<QueryResponse>(res);
}

export async function fetchEvaluationReport(): Promise<EvaluationReport> {
  const res = await fetch('/api/eval');
  return handleJsonResponse<EvaluationReport>(res);
}

export async function runEvaluationReport(
  mode: 'all' | RetrievalMethod = 'all'
): Promise<EvaluationReport> {
  const res = await fetch('/api/eval/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode }),
  });
  return handleJsonResponse<EvaluationReport>(res);
}
