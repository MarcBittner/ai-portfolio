import { BUNDLES, DEFAULT_TENANT } from "./corpus";
import { extractAll, type Claim } from "./extract";
import { Index } from "./retrieval";
import { Store } from "./store";

export const PROJECT = "Sunfield Solar 2 (synthetic)";

export class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

interface State {
  store: Store;
  indexes: Map<string, Index>;
  claims: Map<string, Claim[]>;
}
const g = globalThis as unknown as { __dmemo?: State };
const state: State = (g.__dmemo ??= { store: new Store(), indexes: new Map(), claims: new Map() });
export const store = state.store;

export function tenantIndex(xTenant: string | null, xSession: string | null = null): { tenant: string; base: string; index: Index } {
  const base = xTenant || DEFAULT_TENANT;
  if (!Object.hasOwn(BUNDLES, base)) throw new HttpError(404, "unknown tenant");
  if (!state.indexes.has(base)) state.indexes.set(base, new Index(BUNDLES[base]()));
  const sess = (xSession ?? "").replace(/[^A-Za-z0-9]/g, "").slice(0, 24);
  return { tenant: sess ? `${base}~${sess}` : base, base, index: state.indexes.get(base)! };
}

export function baseClaims(base: string, index: Index): Claim[] {
  if (!state.claims.has(base)) state.claims.set(base, extractAll(index));
  return state.claims.get(base)!;
}

export function merged(tenant: string, base: string, index: Index): Claim[] {
  const items = new Map(store.queue(tenant).map((q) => [q.key, q]));
  return baseClaims(base, index).map((c) => {
    const q = items.get(c.term);
    let out: Claim = c;
    if (q?.status === "corrected") {
      out = {
        ...c, status: "corrected", value: q.value, doc: q.doc ?? undefined, page: q.page ?? undefined,
        doc_title: q.doc && index.docs.has(q.doc) ? index.docs.get(q.doc)!.title : (q.doc ?? undefined),
        reviewer_note: q.note, reviewer_attested: true,
      };
    } else if (q?.status === "approved") out = { ...c, status: "approved" };
    else if (q?.status === "confirmed_absent") out = { ...c, status: "confirmed_absent" };
    return q ? { ...out, queue_status: q.status } : out;
  });
}

export function enqueueOpen(tenant: string, claims: Claim[]): void {
  for (const c of claims) {
    const decided = new Set(store.queue(tenant).filter((q) => q.status !== "open").map((q) => q.key));
    if (decided.has(c.term)) continue;
    if (c.status === "review" || c.status === "not_found") store.enqueue(tenant, c.term, "term", c.label, c.reason!);
    else if (c.status === "found" && c.scan) store.enqueue(tenant, c.term, "scan", c.label, "read from a scanned page; confirm against the image");
  }
}
