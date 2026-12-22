export type Alarm = { asset: string; sensor: string; text: string; name: string };
export type Site = { id: string; name: string; shift: string; alarms: Alarm[] };
export type Trend = {
  tag: string; name: string; unit: string; before: number; now: number; past_limit: boolean;
  direction: "up" | "down" | "steady"; high: number | null; low: number | null; values: number[];
};
export type Cause = { key: string; name: string; score: number; fits: string[]; against: string[]; not_measured: string[] };
export type Order = {
  id: string; asset: string; title: string; priority: string; steps: string[]; parts: string[]; permits: string[];
  cites: string[]; status: "draft" | "approved" | "rejected" | "closed"; reason: string; found: boolean | null;
};
export type Case = {
  asset: string; name: string; cause: string | null; causes: Cause[]; trends: Trend[]; work_order: Order;
  graph: { from: string; relation: string; to: string; tag: string; name: string }[];
  documents: { id: string; kind: string; title: string; date: string; text: string }[];
  trace: { agent: string; tool: string; result: string }[];
  handover: { text: string; source: string; checked: string };
};
export type Summary = {
  alarms: number; drafted: number; reviewed: number; used: number; edited: number; rejected: number;
  net_value: number; cost_per_hour: number; feedback: string[]; orders: Order[];
  value: { asset: string; hours: number; avoided: number; repair: number; net: number }[];
};
export type PackCheck = { ok: boolean; problems: string[]; results?: string[] };

const visitor = Math.random().toString(36).slice(2);

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail ?? `Request failed (${res.status})`);
  return data as T;
}
