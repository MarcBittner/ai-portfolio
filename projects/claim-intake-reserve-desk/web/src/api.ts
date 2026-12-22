export type Report = { id: number; channel: string; body: string; status: string; reason: string | null; claim: string | null };
export type Claim = {
  id: number; number: string; holder: string; state: string; peril: string; loss_on: string; adjuster: string;
  reserve_cents: number; paid_cents: number; available_cents: number; needs_approval: boolean;
  next_task: string | null; next_due: string | null;
};
export type Board = {
  reports: Report[]; claims: Claim[];
  totals: { waiting: number; opened: number; held: number; reserve_cents: number; paid_cents: number };
};
export type Actor = { id: number; name: string; authority_cents: number; supervisor: boolean };
export type Detail = Claim & {
  policy: string; estimate_cents: number; deductible_cents: number; limit_cents: number; adjuster_id: number;
  diaries: { id: number; task: string; due_on: string; done: boolean }[];
  payments: { id: number; amount_cents: number; payee: string; status: string; requested_by: string; approved_by: string | null }[];
  events: string[]; actors: Actor[];
};

export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api/${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? `The server answered ${res.status}`);
  return data as T;
}
