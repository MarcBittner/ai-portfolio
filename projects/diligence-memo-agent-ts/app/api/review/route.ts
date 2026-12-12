import { guard, hdr, jsonBody } from "@/lib/http";
import type { Action } from "@/lib/store";
import { baseClaims, HttpError, store, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

const ACTIONS = ["approve", "correct", "confirm_absent"];
const str = (v: unknown, max: number) => (typeof v === "string" && v.length <= max ? v : null);

export function POST(req: Request) {
  return guard(async () => {
    const b = await jsonBody(req);
    const key = str(b.key, 120);
    const action = typeof b.action === "string" && ACTIONS.includes(b.action) ? (b.action as Action) : null;
    if (!key || !action) throw new HttpError(422, "key and a valid action are required");
    const value = str(b.value, 120);
    const doc = str(b.doc, 20);
    const note = str(b.note, 300);
    const actor = str(b.actor, 40) || "reviewer";
    const page = typeof b.page === "number" && Number.isInteger(b.page) ? b.page : null;
    const { xTenant, xSession } = hdr(req);
    const { tenant, base, index } = tenantIndex(xTenant, xSession);
    if (!store.queue(tenant).some((q) => q.key === key)) throw new HttpError(404, "no such queue item");
    const claim = baseClaims(base, index).find((c) => c.term === key);
    const state = claim ? claim.status : "question";
    if (action === "approve" && state !== "found") throw new HttpError(422, "only an extracted value can be approved");
    if (action === "confirm_absent" && state !== "not_found" && state !== "question") {
      throw new HttpError(422, "absence can only be confirmed for a term with no value found");
    }
    if (action === "correct") {
      if (!value || !value.trim()) throw new HttpError(422, "a correction needs a value");
      const d = index.docs.get(doc ?? "");
      if (!d || !page || page < 1 || page > d.pages.length) throw new HttpError(422, "a correction must cite an existing document and page");
    }
    const e = store.decide(tenant, key, action, actor, value, doc, page, note);
    return { ok: true, audit: e };
  });
}
