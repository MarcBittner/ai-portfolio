export interface Claim {
  claimNo: string;
  facility: string;
  payer: string;
  billedCents: number;
  expectedCents: number;
  paidCents: number;
  openCents: number;
  position: string;
  reasonCode: string | null;
  reason: string | null;
  daysToDeadline: number;
  followUp: string;
  owner: string | null;
}

export interface ClaimDetail extends Claim {
  remits: { remitNo: string; paidCents: number; reasonCode: string | null; postedOn: string; batchId: number }[];
  requests: { id: number; note: string; requestedBy: string }[];
  history: AuditRow[];
  actions: { action: string; blocked: string | null }[];
}

export interface AuditRow {
  seq: number;
  at: string;
  actor: string;
  role: string;
  action: string;
  claimNo: string | null;
  detail: string;
  hash: string;
}

export interface Overview {
  claims: Claim[];
  feeds: {
    feed: string;
    refreshHours: number;
    columns: Record<string, string>;
    totalColumn: string;
    asOf: string | null;
    ageHours: number | null;
    fresh: boolean;
    refused: string[] | null;
  }[];
  batches: { id: number; feed: string; asOf: string; receivedAt: string; accepted: boolean; rowCount: number; problems: string[] }[];
  checks: { name: string; ok: boolean; detail: string }[];
  certifications: {
    id: number;
    createdAt: string;
    certifiedBy: string;
    claimCount: number;
    openCents: number;
    sha256: string;
    intact: boolean;
  }[];
  scenarios: Record<string, string>;
  certifyBlocked: string | null;
}

let token = "";

export async function signIn(userId: string) {
  const res = await fetch("/api/session", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ userId }) });
  token = (await res.json()).token;
}

async function request(path: string, body?: unknown): Promise<Response> {
  const res = await fetch(`/api/${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${token}` },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.message ?? `Request failed (${res.status}).`);
  return res;
}

export const get = async <T,>(path: string): Promise<T> => (await request(path)).json();
export const post = async <T,>(path: string, body: unknown): Promise<T> => (await request(path, body)).json();
export const getText = async (path: string) => (await request(path)).text();

export const money = (cents: number) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
export const when = (iso: string) => new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
