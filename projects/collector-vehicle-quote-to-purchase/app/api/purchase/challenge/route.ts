import { issueChallenge } from "@/lib/purchase";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const out = issueChallenge(body);
  if (!out.ok) return Response.json({ error: out.error }, { status: out.status, headers: NO_STORE });
  return Response.json({ csrfToken: out.csrfToken, expiresAt: out.expiresAt }, { headers: NO_STORE });
}
