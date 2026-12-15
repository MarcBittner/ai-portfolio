import { guard, hdr } from "@/lib/http";
import { resetTenant, tenantOf } from "@/lib/state";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    resetTenant(tenantOf(xTenant, xSession).tenant);
    return { ok: true };
  });
}
