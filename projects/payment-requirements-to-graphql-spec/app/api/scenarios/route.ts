import { evaluateRules } from "@/lib/analyze";
import { isRuleId } from "@/lib/rules";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  const ids = Array.isArray(body?.enabled) ? body.enabled.filter((x: unknown) => typeof x === "string" && isRuleId(x)) : [];
  return Response.json(await evaluateRules(ids));
}
