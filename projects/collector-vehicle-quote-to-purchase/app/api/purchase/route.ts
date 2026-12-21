import { bindPolicy } from "@/lib/purchase";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const out = bindPolicy(body);
  if (!out.ok) return Response.json({ error: out.error }, { status: out.status, headers: NO_STORE });
  return Response.json({ policy: out.policy, replayed: out.replayed }, { headers: NO_STORE });
}
