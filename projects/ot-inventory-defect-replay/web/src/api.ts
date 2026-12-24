export type Ticket = { id: string; title: string; report: string; expected: string; events: number };
export type Check = { id: string; name: string; sql: string; passed: boolean; first_bad_step: number | null; rows: Record<string, string | number>[] };
export type Step = { seq: number; log: string; broken: string[]; event: Record<string, string | number> };
export type Asset = { key: string; site: string; mac: string; ip: string; hostname: string; firmware: string; last_seen: string };
export type Replay = { ticket: string; fixes: string[]; steps: Step[]; checks: Check[]; first_divergence: number | null; assets: Asset[]; alerts: { event_id: string; asset: string; type: string }[] };
export type Suite = { fixes: string[]; passed: boolean; rows: { ticket: string; title: string; passed: boolean; failed: string[] }[] };
export type Report = { markdown: string; identifiers_total: number; identifiers_in_report: number };
export type Catalog = { fixes: Record<string, string>; tickets: Ticket[] };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error(`The server answered ${res.status}. Try again.`);
  return res.json() as Promise<T>;
}
