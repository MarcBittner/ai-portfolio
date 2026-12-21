import { submitApplication } from "@/lib/application";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const out = submitApplication(body);
  if (!out.ok) {
    return Response.json({ error: out.error, errors: out.errors }, { status: out.status, headers: NO_STORE });
  }
  return Response.json({ application: out.application }, { headers: NO_STORE });
}
