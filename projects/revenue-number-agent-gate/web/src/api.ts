export const TABLES = ["crm", "billing", "ledger", "rates", "notices", "loads"] as const;
export type Table = (typeof TABLES)[number];
export type Texts = Record<Table | "contracts" | "now", string>;
export interface Write { system: string; id: string; field: string; value: string; why: string }
export interface Judged extends Write { ok: boolean; reason: string; firm: string }
export interface Order extends Texts { reads: string[]; writes: Write[] }

export interface Firm {
  id: string; firm: string; amount: number; note: string; crm: Record<string, string>; billing: Record<string, string>;
  sent: string | null; days: number | null; escalate: boolean;
}
export interface Cause {
  id: string; title: string; leg: "crm" | "ledger"; who: "ours" | "crm" | "billing" | "ledger" | "nobody"; owner: string;
  fix_days: number | null; amount: number; firms: Firm[];
}
export interface Agent {
  name: string; does: string; needs: string[]; verdict: "run" | "partly" | "stop"; why: string;
  ready: number | null; held: number | null; held_firms: string[];
}
export interface Result {
  totals: { crm: number; billing: number; ledger: number };
  firms: { all: number; agree: number; wrong: number };
  booked_month: string; causes: Cause[]; agents: Agent[];
  loads: { system: string; loaded_at: string; problem: string; owner: string }[];
  written: Write[];
}
export interface Proposal { source: "model" | "rules" | "none"; why: string; writes: Judged[] }

async function call<T>(path: string, body?: unknown, stop?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: stop } : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: stop });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server cannot be reached. It may be starting. Try again in a few seconds.");
  }
  const got = await r.json().catch(() => ({ detail: "The server gave an answer that cannot be read. Try again." }));
  if (!r.ok) throw new Error(typeof got.detail === "string" ? got.detail : "The server could not answer. Try again.");
  return got as T;
}

export const getSample = () => call<Texts>("/api/sample");
export const getSql = () => call<Record<string, string>>("/api/sql");
export const decide = (order: Order, stop?: AbortSignal) => call<Result>("/api/decide", order, stop);
export const propose = (order: Order) => call<Proposal>("/api/propose", order);
