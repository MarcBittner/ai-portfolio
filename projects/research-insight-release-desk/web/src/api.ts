export type Guards = { cite: boolean; planted: boolean; pii: boolean; backstop: boolean };
export type Config = { retrieval: string; prompt: string; guards: Guards };
export type Response_ = { id: string; participant: string; method: string; topic: string; text: string };
export type Study = {
  study: { name: string; methods: string };
  responses: Response_[];
  cases: { id: string; question: string; gold: string[] }[];
  prompts: Record<string, string>;
};
export type Span = { name: string; ms: number; detail: string };
export type Answer = {
  question: string; answer: string; raw: string; hits: Response_[]; notes: string[]; model: string; source: string;
  spans: Span[]; latency_ms: number; tokens_in: number; tokens_out: number; cost_usd: number; trace_id: number;
  support: { claim: string; ok: boolean }[];
};
export type Row = {
  id: string; question: string; kind: string; gold: string[]; passed: boolean; answer: string;
  checks: Record<string, boolean | null>;
};
export type Suite = { rows: Row[]; passed: number; total: number; p95_ms: number; cost_per_answer: number };
export type Release = { verdict: string; rules: { rule: string; ok: boolean; value: string }[]; live: Suite; candidate: Suite };
export type Trace = {
  id: number; day: number; source: string; question: string; version: string; status: string; flag: string;
  latency_ms: number; tokens_in: number; tokens_out: number;
  detail?: { spans: Span[]; answer: string; raw: string; hits: Response_[]; model: string; source: string } | null;
};
export type Monitor = {
  days: Record<string, number>[];
  traces: Trace[];
  alerts: { metric: string; name: string; limit: number; unit: string; latest: number; days_over: number[]; runbook: string[] }[];
  sql: string;
  cases: { id: string; question: string }[];
};

function sessionId(): string {
  let id = sessionStorage.getItem("session");
  if (!id) {
    id = Math.random().toString(36).slice(2) + Date.now().toString(36);
    sessionStorage.setItem("session", id);
  }
  return id;
}

export async function api<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: { "content-type": "application/json", "x-session": sessionId() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${r.status})`);
  return data as T;
}
