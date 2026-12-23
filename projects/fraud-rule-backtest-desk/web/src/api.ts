export interface Rule {
  name: string; kind: "deposit" | "transfer_in" | "transfer_out" | "card";
  min_amount: number; max_amount: number; window_hours: number; min_count: number; min_total: number;
  new_device_only: boolean; cashout_percent: number; cashout_hours: number;
}
export interface Summary {
  alerts: number; caught: number; targets: number; missed: string[]; false_positives: number;
  precision: number; recall: number; per_week: number;
}
export interface Scenario { id: string; title: string; story: string; live: Rule; draft: Rule; live_result: Summary }
export interface Alert { account_id: string; when: string; count: number; total: number; label: string | null }
export interface Result { alerts: Alert[]; summary: Summary; sql: string; params: Record<string, string | number> }
export interface Published { version: number; scenario: string; rule: Rule; summary: Summary; mode: string }
export interface Txn { id: string; when: string; kind: string; amount: number; counterparty: string; device: string }
export interface Case {
  account_id: string; segment: string; rule_name: string; status: string; recommendation: "escalate" | "close";
  reason: string; note: string; filing: string | null; transactions: Txn[];
  checks: { check: string; flagged: boolean; finding: string; evidence: string[] }[];
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Error(errorText(data, res.status));
  return data as T;
}

export function errorText(data: unknown, status: number): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join("; ");
  return `The server did not answer (${status}). Try again in a moment.`;
}

export const money = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 2 });
