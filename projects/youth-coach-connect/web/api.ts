import type { CoachingRequest, Snapshot } from '../shared/types';
import { Rejected, type Transport } from '../mobile/outbox';

const session = Math.random().toString(36).slice(2) + Date.now().toString(36);

export async function call(path: string, body?: unknown, headers: Record<string, string> = {}) {
  const res = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'x-demo-session': session, 'content-type': 'application/json', ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(5000),
  });
  const json = await res.json();
  if (res.status >= 400 && res.status < 500) throw new Rejected(json.error);
  if (!res.ok) throw new Error(json.error);
  return json;
}

export const loadState = (): Promise<Snapshot> => call('/api/state');

/** Poor signal: the server receives the first attempt but the phone never gets the answer. */
export const transport = (dropReply: boolean): Transport => async (pending) => {
  const request: CoachingRequest = await call('/api/requests', pending.body, { 'idempotency-key': pending.key });
  if (dropReply && pending.attempts === 1) throw new Error('reply lost');
  return request;
};
