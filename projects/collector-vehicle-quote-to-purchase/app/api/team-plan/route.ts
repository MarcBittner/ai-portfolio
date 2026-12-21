import { runTeamPlan } from "@/lib/team";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const facts = body.facts && typeof body.facts === "object" ? body.facts : body;
  return Response.json({ review: runTeamPlan(facts) }, { headers: NO_STORE });
}
