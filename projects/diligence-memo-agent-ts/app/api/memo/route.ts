import { guard, hdr } from "@/lib/http";
import { buildMemo } from "@/lib/memo";
import { merged, PROJECT, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    const { tenant, base, index } = tenantIndex(xTenant, xSession);
    return buildMemo(merged(tenant, base, index), PROJECT);
  });
}
