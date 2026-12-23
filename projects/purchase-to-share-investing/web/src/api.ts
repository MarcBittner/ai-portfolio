export type Status = 'queued' | 'invested' | 'needs-match' | 'skipped' | 'failed';

export interface State {
  broker: 'up' | 'down' | 'lost-reply';
  monthlyCapCents: number;
  monthCents: number;
  holdings: { brandId: string; name: string; ticker: string; shares: number; investedCents: number; valueCents: number }[];
  rules: { brandId: string; name: string; amountCents: number; paused: boolean }[];
  purchases: {
    id: string;
    descriptor: string;
    shop?: string;
    amountCents: number;
    status: Status;
    note: string;
    trail: { step: string; ok: boolean; detail: string }[];
  }[];
  reconciliation: { brokerOrders: number; ledgerEntries: number; missingFromLedger: string[]; ok: boolean };
  shops: { key: string; label: string; amountCents: number }[];
}

let token = '';

export async function signIn(fresh = false) {
  token = (!fresh && sessionStorage.getItem('token')) || '';
  if (token) return;
  const r = await fetch('/api/session', { method: 'POST' });
  if (!r.ok) throw new Error('Could not start a demo account');
  token = (await r.json()).token;
  sessionStorage.setItem('token', token);
}

export async function call<T = unknown>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const r = await fetch(`/api/me${path}`, {
    method,
    headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const json = await r.json().catch(() => ({}));
  if (r.status === 401 && path === '/state') {
    await signIn(true);
    return call<T>(path);
  }
  if (!r.ok) throw new Error(json.error ?? 'Request failed');
  return json as T;
}

export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;
