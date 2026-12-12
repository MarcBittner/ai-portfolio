import { guard, hdr } from "@/lib/http";
import { baseClaims, store, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    const { tenant, base, index } = tenantIndex(xTenant, xSession);
    const hints = new Map(baseClaims(base, index).map((c) => [c.term, c.hint ?? null]));
    return { items: store.queue(tenant).map((q) => ({ ...q, hint: hints.get(q.key) ?? null })) };
  });
}
