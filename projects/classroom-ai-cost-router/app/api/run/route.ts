import { DISTRICTS, meter } from "@/lib/db";
import { parseScenario } from "@/lib/router";
import { runRequest } from "@/lib/run";

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  if (typeof body?.input !== "string" || !body.input.trim()) return Response.json({ error: "input is required" }, { status: 400 });
  const visitor = req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "local";
  const res = await runRequest(body.feature, body.input, parseScenario(body.scenario), visitor);
  if (!res) return Response.json({ error: "unknown feature" }, { status: 400 });
  if (res.tokens && res.route.model) await meter(DISTRICTS[0], res.route.feature, res.route.model, res.tokens.in, res.tokens.out);
  return Response.json(res);
}
