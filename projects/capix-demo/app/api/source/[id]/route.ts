import { guard } from "@/lib/http";
import { HttpError } from "@/lib/state";
import { SOURCE_BY_ID } from "@/lib/universe";

export const dynamic = "force-dynamic";

export function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  return guard(async () => {
    const s = SOURCE_BY_ID.get((await ctx.params).id);
    if (!s) throw new HttpError(404, "no such source");
    return { id: s.id, kind: s.kind, date: s.date, title: s.title, synthetic: true, paras: s.paras.map((p) => p.text) };
  });
}
