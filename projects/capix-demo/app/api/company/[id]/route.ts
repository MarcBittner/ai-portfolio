import { guard } from "@/lib/http";
import { profile } from "@/lib/profile";
import { HttpError } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  return guard(async () => {
    const p = profile((await ctx.params).id);
    if (!p) throw new HttpError(404, "no such company");
    return p;
  });
}
