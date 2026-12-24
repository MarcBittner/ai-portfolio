export type State = "held" | "stopped" | "ready" | "posted";
export interface CauseRef { id: string; title: string }
export interface StatementRow {
  store: string; name: string; currency: string; decimals: number; statement: string;
  sales: number; value: number; usd: number; failed: number; causes: CauseRef[]; state: State;
}
export interface CauseRow { id: string; title: string; stores: string[]; sales: number; heldUsd: number; frees: string[]; freesUsd: number }
export interface Change { at: string; cause: string; fix: string; detail: string; sales: number }
export interface Day { date: string; statements: StatementRow[]; causes: CauseRow[]; changes: Change[] }

export interface ControlChange { name: string; scope: string; before: number; after: number; offAfter: boolean; money: boolean; currency: string; decimals: number }
export interface Fix {
  id: string; title: string; detail: string; accepted: boolean; validationPasses: boolean; moneyAndStock: string; frees: string[];
  reasons: string[]; moreReasons: number; controls: ControlChange[];
}
export interface FailedSale {
  currency: string; decimals: number; receipt?: string; number?: number; time?: string; total?: number; paid?: number; lines?: number; problem: string;
}
export interface CauseDetail {
  id: string; kind: string; title: string; summary: string; followUp?: string; stores: string[]; fingerprint: string;
  evidence: { fits?: boolean; text: string }[]; sales: FailedSale[]; fixes: Fix[];
}
export interface Step { step: string; name: string; state: "waiting" | "done" | "unknown"; voucher?: string; note?: string }
export interface Voucher { number: string; step: string; currency: string; entries: { account: string; debit: number; credit: number }[] }
export interface Statement {
  store: string; name: string; currency: string; decimals: number; usdRate: number; statement: string; state: State; sales: number; value: number;
  leftOut: { id: string; receipt: string; excluded: string }[]; causes: CauseRef[];
  controls: { name: string; money: boolean; expected: number; actual: number; off: number; rows: number }[];
  steps: Step[]; vouchers: Voucher[]; receivableLeft: number;
}
export interface CheckResult { ready: boolean; sales: number; total: number; notSupplied: string[]; causes: CauseDetail[] }

export class ApiError extends Error {
  constructor(message: string, readonly reasons: string[], readonly status: number) { super(message); }
}

async function call<T>(url: string, body?: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body });
  } catch {
    throw new ApiError("The desk did not answer. Check the connection and try again.", [], 0);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new ApiError(data?.error ?? `The desk answered ${response.status}.`, data?.reasons ?? [], response.status);
  return data as T;
}

export const api = {
  day: () => call<Day>("/api/day"),
  reset: () => call<Day>("/api/reset", "{}"),
  cause: (id: string) => call<CauseDetail>(`/api/causes/${encodeURIComponent(id)}`),
  fix: (id: string, fix: string, fingerprint: string) =>
    call<{ frees: string[]; day: Day }>(`/api/causes/${encodeURIComponent(id)}/fix`, JSON.stringify({ fix, fingerprint })),
  statement: (store: string) => call<Statement>(`/api/statements/${store}`),
  post: (store: string, fault: string) => call<Statement>(`/api/statements/${store}/post`, JSON.stringify({ fault })),
  example: () => call<unknown>("/api/check/example"),
  check: (text: string) => call<CheckResult>("/api/check", text),
};

export const money = (value: number, decimals: number, currency = "") =>
  `${value.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${currency && ` ${currency}`}`;
export const usd = (value: number) => `$${Math.round(value).toLocaleString("en-US")}`;
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
