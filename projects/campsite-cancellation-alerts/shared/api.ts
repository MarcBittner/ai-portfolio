import type { AlertRequest, VisitorState } from './domain';

export interface Client {
  state(): Promise<VisitorState>;
  send(requests: AlertRequest[]): Promise<VisitorState>;
}

export const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

export function createClient(base: string, visitor: string): Client {
  const call = async (path: string, body?: unknown): Promise<VisitorState> => {
    const res = await fetch(`${base}${path}`, {
      method: body ? 'POST' : 'GET',
      headers: { 'content-type': 'application/json', 'x-visitor': visitor },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) throw new Error(`Request failed (${res.status})`);
    return res.json();
  };
  return {
    state: () => call('/api/state'),
    send: (requests) => call('/api/sync', { requests }),
  };
}
