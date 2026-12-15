import { enrich, needsReview, REVIEW_BELOW, type CrmRow } from "./crm";
import { Store } from "./store";

export const FUNDS = { "fund-a": "Fund A", "fund-b": "Fund B" } as const;
export const DEFAULT_FUND = "fund-a";
const FUND_B_WATCHLIST = "name,website,stage,hq\nBrightmint,,,\nSunmoss,,,\nBuildfern,,,";

export class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

interface State { store: Store; crm: Map<string, CrmRow[]> }
const g = globalThis as unknown as { __capix?: State };
const state: State = (g.__capix ??= { store: new Store(), crm: new Map() });
export const store = state.store;

export function tenantOf(xTenant: string | null, xSession: string | null): { tenant: string; fund: string } {
  const fund = xTenant || DEFAULT_FUND;
  if (!Object.hasOwn(FUNDS, fund)) throw new HttpError(404, "unknown workspace");
  const sess = (xSession ?? "").replace(/[^A-Za-z0-9]/g, "").slice(0, 24);
  const tenant = sess ? `${fund}~${sess}` : fund;
  if (fund === "fund-b" && !state.crm.has(tenant)) {
    load(tenant, FUND_B_WATCHLIST, "seed-fund-b-watchlist.csv", "system");
  }
  return { tenant, fund };
}

export function rowsOf(tenant: string): CrmRow[] {
  return (state.crm.get(tenant) ?? []).map((r) => structuredClone(r));
}

export function load(tenant: string, csv: string, filename: string, actor: string): CrmRow[] {
  const { rows, error } = enrich(csv);
  if (error) throw new HttpError(422, error);
  state.crm.set(tenant, rows);
  if (state.crm.size > 400) {
    const oldest = state.crm.keys().next().value as string;
    if (oldest !== tenant) resetTenant(oldest);
  }
  store.items = store.items.filter((q) => q.tenant !== tenant);
  store.record(tenant, actor, "csv_upload", filename, { rows: rows.length });
  for (const r of rows) {
    for (const f of ["stage", "hq"] as const) {
      const s = r.fields[f];
      if (s.status === "filled") store.record(tenant, "system", "filled", `${r.n}:${f}`, { value: s.value, confidence: s.confidence, source: s.evidence!.source });
      if (needsReview(s)) {
        store.enqueue(tenant, {
          key: `${r.n}:${f}`, row: r.n, field: f, company: r.name, proposed: s.value, confidence: s.confidence,
          source: s.evidence?.source ?? null, reason: s.status === "not_found" ? (s.note ?? "no source") : `confidence ${s.confidence} is below ${REVIEW_BELOW}${s.note ? " (" + s.note + ")" : ""}`,
        });
      }
    }
  }
  return rows;
}

export function decide(tenant: string, key: string, action: "approve" | "correct" | "reject", actor: string, value: string | null) {
  const q = store.queue(tenant).find((x) => x.key === key);
  const rows = state.crm.get(tenant) ?? [];
  if (!q) throw new HttpError(404, "no such queue item");
  if (q.status !== "open") throw new HttpError(409, "already decided");
  const row = rows.find((r) => r.n === q.row)!;
  const f = row.fields[q.field as "stage" | "hq"];
  if (action === "approve") {
    if (f.status !== "review") throw new HttpError(422, "only a proposed value can be approved; correct it instead");
    f.status = "approved";
  } else if (action === "correct") {
    if (!value || !value.trim()) throw new HttpError(422, "a correction needs a value");
    Object.assign(f, { value: value.trim(), status: "corrected", note: "entered by a reviewer" });
  } else {
    Object.assign(f, { value: null, status: "rejected" });
  }
  return store.decide(tenant, key, action === "approve" ? "approved" : action === "correct" ? "corrected" : "rejected", actor, f.value);
}

export function resetTenant(tenant: string): void {
  store.clear(tenant);
  state.crm.delete(tenant);
}
