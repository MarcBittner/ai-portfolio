import { parseScenario, plan } from "@/lib/router";

export async function POST(req: Request) {
  return Response.json(plan(parseScenario(await req.json().catch(() => null))));
}
