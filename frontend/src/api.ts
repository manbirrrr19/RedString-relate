import type {
  AskResponse,
  BatchIngestResponse,
  GraphResponse,
  HealthResponse,
  IngestResponse,
  NodeEvidenceResponse,
  PathResponse,
  RedFlagsResponse,
} from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthResponse>('/api/health'),

  getGraph: () => requestJson<GraphResponse>('/api/graph'),

  getNodeEvidence: (nodeId: string) =>
    requestJson<NodeEvidenceResponse>(`/api/node/${encodeURIComponent(nodeId)}`),

  findPath: (sourceId: string, targetId: string, maxHops = 5) =>
    requestJson<PathResponse>(
      `/api/path?source=${encodeURIComponent(sourceId)}&target=${encodeURIComponent(targetId)}&max_hops=${maxHops}`
    ),

  getRedFlags: () => requestJson<RedFlagsResponse>('/api/red-flags'),

  ingestText: (payload: {
    title: string;
    text: string;
    date: string;
    source_type: string;
  }) =>
    requestJson<IngestResponse>('/api/ingest/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  ingestFile: (file: File, title?: string, sourceType = 'Uploaded File') => {
    const form = new FormData();
    form.append('file', file);
    if (title) form.append('title', title);
    form.append('source_type', sourceType);
    return requestJson<IngestResponse>('/api/ingest/file', {
      method: 'POST',
      body: form,
    });
  },

  ingestFiles: (files: File[], sourceType = 'Uploaded Document') => {
    const form = new FormData();
    for (const f of files) {
      form.append('files', f);
    }
    form.append('source_type', sourceType);
    return requestJson<BatchIngestResponse>('/api/ingest/files', {
      method: 'POST',
      body: form,
    });
  },

  renameCase: (caseName: string) =>
    requestJson<GraphResponse>('/api/case/rename', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case_name: caseName }),
    }),

  dropLeakedMemo: () =>
    requestJson<IngestResponse>('/api/demo/drop-leaked-memo', { method: 'POST' }),

  resetDemo: () =>
    requestJson<GraphResponse>('/api/demo/reset', { method: 'POST' }),

  newBlankCase: (caseName = 'Untitled Investigation') =>
    requestJson<GraphResponse>(
      `/api/case/new?case_name=${encodeURIComponent(caseName)}`,
      { method: 'POST' }
    ),

  askCase: (question: string) =>
    requestJson<AskResponse>('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    }),

  importCaseFile: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return requestJson<GraphResponse>('/api/case/import', {
      method: 'POST',
      body: form,
    });
  },

  exportCaseUrl: '/api/case/export',
};
