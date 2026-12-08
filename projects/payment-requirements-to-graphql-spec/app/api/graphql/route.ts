import { buildApi } from "@/lib/engine";
import { RULE_IDS, isRuleId, type RuleId } from "@/lib/rules";

export const dynamic = "force-dynamic";

// A fresh in-memory ledger per request: the endpoint is a sandbox for the generated schema.
export async function POST(req: Request) {
  const url = new URL(req.url);
  const enabled = (url.searchParams.get("rules") ?? RULE_IDS.join(",")).split(",").filter(isRuleId) as RuleId[];
  const body = await req.json().catch(() => null);
  if (typeof body?.query !== "string") return Response.json({ errors: [{ message: "query is required" }] }, { status: 400 });
  const api = buildApi(new Set(enabled));
  return Response.json(await api.run(body.query, body.variables));
}
