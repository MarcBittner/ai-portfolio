import { guard, hdr } from "@/lib/http";
import { baseClaims, enqueueOpen, merged, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function POST(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    const { tenant, base, index } = tenantIndex(xTenant, xSession);
    enqueueOpen(tenant, baseClaims(base, index));
    const claims = merged(tenant, base, index);
    const count = (...s: string[]) => claims.filter((c) => s.includes(c.status)).length;
    return {
      claims,
      summary: {
        total: claims.length,
        established: count("found", "approved", "corrected"),
        routed: count("review", "not_found"),
        absent_confirmed: count("confirmed_absent"),
      },
    };
  });
}
