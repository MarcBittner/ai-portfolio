import { guard, hdr } from "@/lib/http";
import { parseRules, proposeWithModel, type Criterion } from "@/lib/intent";
import { searchUniverse } from "@/lib/search";
import { HttpError, store, tenantOf } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(async () => {
    const url = new URL(req.url);
    const q = (url.searchParams.get("q") ?? "").trim();
    if (q.length < 3 || q.length > 200) throw new HttpError(422, "query must be 3 to 200 characters");
    const { xTenant, xSession } = hdr(req);
    const { tenant } = tenantOf(xTenant, xSession);

    let criteria: Criterion[] = parseRules(q);
    let tier = "Rules engine (no model)";
    let note = "No model was called. Words in the sentence were matched to sectors, stages, cities and hiring.";
    let rejected: { raw: unknown; reason: string }[] = [];
    if (url.searchParams.get("mode") === "model") {
      const m = await proposeWithModel(q);
      note = m.note;
      if (m.ok && m.verified && m.verified.accepted.length) {
        criteria = m.verified.accepted;
        rejected = m.verified.rejected;
        tier = "Model proposal, each criterion verified by code";
      }
    }
    if (!criteria.length) throw new HttpError(422, "no sector, stage, city or hiring criterion recognised in that sentence");
    const { results, excluded } = searchUniverse(q, criteria);
    store.record(tenant, "analyst", "search", q, { criteria: criteria.map((c) => `${c.field}=${c.value}`), results: results.length });
    return { query: q, parser: { tier, note, criteria, rejected }, results, excluded };
  });
}
