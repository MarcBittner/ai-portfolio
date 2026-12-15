import { guard, hdr, jsonBody } from "@/lib/http";
import { decide, HttpError, tenantOf } from "@/lib/state";

export const dynamic = "force-dynamic";

const ACTIONS = ["approve", "correct", "reject"] as const;

export function POST(req: Request) {
  return guard(async () => {
    const b = await jsonBody(req);
    const key = typeof b.key === "string" && b.key.length <= 20 ? b.key : null;
    const action = ACTIONS.find((a) => a === b.action);
    if (!key || !action) throw new HttpError(422, "key and a valid action are required");
    const value = typeof b.value === "string" && b.value.length <= 120 ? b.value : null;
    const actor = typeof b.actor === "string" && b.actor.length <= 40 && b.actor ? b.actor : "reviewer";
    const { xTenant, xSession } = hdr(req);
    return { ok: true, audit: decide(tenantOf(xTenant, xSession).tenant, key, action, actor, value) };
  });
}
