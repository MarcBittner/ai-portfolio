import { simulateOidcFlow, validateIdentityInput } from "@/lib/identity";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const checked = validateIdentityInput(body);
  if (checked.error || !checked.email || !checked.name) {
    return Response.json({ error: "validation_failed", errors: [checked.error ?? "invalid identity input"] }, { status: 400, headers: NO_STORE });
  }
  const flow = simulateOidcFlow(checked.email, checked.name);
  if (!flow.ok) return Response.json({ error: flow.error, steps: flow.steps }, { status: 400, headers: NO_STORE });
  return Response.json({ steps: flow.steps, claims: flow.claims, checks: flow.checks, idToken: flow.idToken }, { headers: NO_STORE });
}
