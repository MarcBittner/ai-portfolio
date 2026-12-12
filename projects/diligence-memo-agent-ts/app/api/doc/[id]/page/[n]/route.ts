import { guard, hdr } from "@/lib/http";
import { HttpError, tenantIndex } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request, ctx: { params: Promise<{ id: string; n: string }> }) {
  return guard(async () => {
    const { id, n } = await ctx.params;
    const { xTenant, xSession } = hdr(req);
    const { index } = tenantIndex(xTenant, xSession);
    const d = index.docs.get(id);
    const num = Number(n);
    if (!d || !Number.isInteger(num) || num < 1 || num > d.pages.length) throw new HttpError(404, "no such page");
    const p = d.pages[num - 1];
    return {
      doc: id, title: d.title, page: num, pages: d.pages.length, text: p.text, scan: p.info.scan,
      rotation: p.info.rotation, repaired_chars: p.info.repaired_chars, redactions: p.redactions,
    };
  });
}
