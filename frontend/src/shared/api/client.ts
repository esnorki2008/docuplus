import type {
  AgentEvent,
  CatalogTable,
  Dashboard,
  PresetSummary,
  RowsPage,
  HealthStatus,
} from '@/shared/types';

const BASE: string = import.meta.env.VITE_API_URL ?? '';

/** Error HTTP con el `detail` que manda FastAPI (p. ej. { code: 'no_data', … }). */
export class ApiError extends Error {
  constructor(public readonly status: number, public readonly detail: unknown) {
    super(`HTTP ${status}`);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    let detail: unknown = null;
    try { detail = ((await res.json()) as { detail?: unknown }).detail ?? null; } catch { /* sin cuerpo */ }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: (): Promise<HealthStatus> => request<HealthStatus>('/api/health'),
  rows: (queryId: string, page = 1, pageSize = 200): Promise<RowsPage> =>
    request<RowsPage>(`/api/queries/${encodeURIComponent(queryId)}/rows?page=${page}&page_size=${pageSize}`),
  catalog: (): Promise<{ tables: CatalogTable[] }> => request<{ tables: CatalogTable[] }>('/api/catalog'),
  presets: (): Promise<{ presets: PresetSummary[] }> => request<{ presets: PresetSummary[] }>('/api/dashboards/presets'),
  preset: (id: string): Promise<{ dashboard: Dashboard }> =>
    request<{ dashboard: Dashboard }>(`/api/dashboards/presets/${encodeURIComponent(id)}`),
};

/** Stream SSE del agente: llama a onEvent por cada paso hasta "done". */
export async function streamAgent(
  message: string,
  previous: string[],
  onEvent: (e: AgentEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${BASE}/api/agent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ message, previous }),
    signal,
  });
  if (!res.ok || !res.body) {
    let detail: unknown = null;
    try { detail = ((await res.json()) as { detail?: unknown }).detail ?? null; } catch { /* sin cuerpo */ }
    throw new ApiError(res.status, detail);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const chunk = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      const data = chunk.split('\n').filter((l) => l.startsWith('data:')).map((l) => l.slice(5).trim()).join('');
      if (!data) continue;
      try { onEvent(JSON.parse(data) as AgentEvent); } catch { /* evento corrupto: se ignora */ }
    }
  }
}
