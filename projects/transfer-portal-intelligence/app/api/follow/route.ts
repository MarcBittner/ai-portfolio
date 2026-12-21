import { q } from "@/lib/db";
import { SCHOOLS } from "@/lib/domain";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const kind = b.kind === "list" ? "list" : "team";
  const ref = String(b.ref ?? "");
  if (kind === "team" && !SCHOOLS.some((s) => s.id === ref)) return Response.json({ error: "unknown team" }, { status: 400 });
  if (kind === "list" && !(await q("SELECT 1 FROM lists WHERE id = $1::int AND visitor = $2", [Number(ref) || 0, vid])).length) return Response.json({ error: "unknown list" }, { status: 400 });
  if (b.on) {
    if ((await q<{ n: number }>("SELECT count(*)::int AS n FROM follows WHERE visitor = $1", [vid]))[0].n >= 60) return Response.json({ error: "follow limit reached" }, { status: 400 });
    await q("INSERT INTO follows (visitor, kind, ref) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING", [vid, kind, ref]);
  } else await q("DELETE FROM follows WHERE visitor = $1 AND kind = $2 AND ref = $3", [vid, kind, ref]);
  return Response.json({ ok: true });
}
