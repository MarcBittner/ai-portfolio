import { OPS, Refused } from "@/lib/ops";
import { ctx } from "@/lib/ui";

export async function POST(req: Request) {
  const b = await req.json().catch(() => null);
  const op = b && typeof b.op === "string" && Object.hasOwn(OPS, b.op) ? OPS[b.op] : null;
  if (!op) return Response.json({ error: "This action does not exist." }, { status: 400 });
  try {
    return Response.json({ ok: true, result: (await op(await ctx(), (b.input ?? {}) as Record<string, unknown>)) ?? null });
  } catch (e) {
    if (e instanceof Refused) return Response.json({ error: e.message }, { status: 422 });
    console.error("act", b.op, e instanceof Error ? e.message : e);
    return Response.json({ error: "That did not work. Please try again." }, { status: 500 });
  }
}
