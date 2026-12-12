import { answer } from "@/lib/ask";
import { guard, hdr, jsonBody } from "@/lib/http";
import { HttpError, store, tenantIndex } from "@/lib/state";
import { BY_KEY } from "@/lib/terms";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(async () => {
    const body = await jsonBody(req);
    const q = typeof body.question === "string" ? body.question : "";
    if (q.length < 3 || q.length > 300) throw new HttpError(422, "question must be 3 to 300 characters");
    const { xTenant, xSession } = hdr(req);
    const { tenant, index } = tenantIndex(xTenant, xSession);
    const res = answer(index, q);
    if (res.verdict === "abstain") {
      const key = res.term ?? "q:" + res.question.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);
      const label = res.term ? BY_KEY[res.term].label : res.question;
      store.enqueue(tenant, key, res.term ? "term" : "question", label, res.reason!);
      res.queued = key;
    }
    return res;
  });
}
