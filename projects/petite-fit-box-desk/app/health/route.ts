export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ status: "ok", model: process.env.LLM_GATEWAY_URL ? "configured" : "rules only" });
}
