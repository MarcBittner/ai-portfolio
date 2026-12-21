import { runReadiness } from "@/lib/readiness";
import { narrateReadiness } from "@/lib/narrate";
import { NO_STORE, readBody } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await readBody(request);
  const facts = body.facts && typeof body.facts === "object" ? body.facts : body;
  const review = runReadiness(facts);
  const visitor =
    (typeof body.visitor === "string" && body.visitor) ||
    request.headers.get("x-visitor-id") ||
    request.headers.get("x-forwarded-for")?.split(",")[0].trim() ||
    "demo-visitor";
  const narration = await narrateReadiness(review, visitor);
  return Response.json({ review, narration }, { headers: NO_STORE });
}
