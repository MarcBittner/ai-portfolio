import { SAMPLE_CSV } from "@/lib/crm";
import { guard, hdr, jsonBody } from "@/lib/http";
import { HttpError, load, rowsOf, store, tenantOf } from "@/lib/state";

export const dynamic = "force-dynamic";

const summary = (tenant: string) => {
  const rows = rowsOf(tenant);
  const fields = rows.flatMap((r) => [r.fields.stage, r.fields.hq]);
  const n = (s: string) => fields.filter((f) => f.status === s).length;
  return { rows, summary: { rows: rows.length, filled: n("filled"), review: n("review"), not_found: n("not_found"), given: n("given") }, open_queue: store.queue(tenant).filter((q) => q.status === "open").length };
};

export function GET(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    return summary(tenantOf(xTenant, xSession).tenant);
  });
}

export function POST(req: Request) {
  return guard(async () => {
    const b = await jsonBody(req);
    const { xTenant, xSession } = hdr(req);
    const { tenant } = tenantOf(xTenant, xSession);
    const csv = b.sample === true ? SAMPLE_CSV : typeof b.csv === "string" ? b.csv : null;
    if (!csv || csv.length > 20000) throw new HttpError(422, "send csv text (at most 20000 characters) or sample: true");
    load(tenant, csv, b.sample === true ? "sample-crm-20-rows.csv" : "upload.csv", "analyst");
    return summary(tenant);
  });
}
