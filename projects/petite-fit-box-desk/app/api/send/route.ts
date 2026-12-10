import { checkSend, type Decision } from "@/lib/fit";
import { parseWithRules } from "@/lib/rules";
import { AREAS, DIRECTIONS, type Signal } from "@/lib/types";
import { body, parseRequest } from "@/lib/request";

export async function POST(req: Request) {
  const b = await body(req);
  const { who, notes } = parseRequest(b);
  if (!who) return Response.json({ error: "unknown customer" }, { status: 404 });
  const sent = (Array.isArray(b.signals) ? b.signals : []).slice(0, 20) as Signal[];
  const signals = sent.filter((s) => AREAS.includes(s?.area) && DIRECTIONS.includes(s?.direction) && who.lastBox.includes(s.itemId));
  const decisions = (Array.isArray(b.decisions) ? b.decisions : []).slice(0, 10).map(
    (d): Decision => ({ itemId: String(d?.itemId), approved: d?.approved === true, overrideReason: String(d?.overrideReason ?? "") }),
  );
  const result = checkSend(who, signals.length ? signals : notes.flatMap(parseWithRules), decisions);
  return Response.json(result, { status: result.ok ? 200 : 422 });
}
