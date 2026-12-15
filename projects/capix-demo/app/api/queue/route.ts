import { guard, hdr } from "@/lib/http";
import { store, tenantOf } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const { xTenant, xSession } = hdr(req);
    return { items: store.queue(tenantOf(xTenant, xSession).tenant) };
  });
}
