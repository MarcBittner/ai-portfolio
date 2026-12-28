import { sb } from "@/lib/db";
import { realTeam } from "@/lib/real";
import { SCHOOLS } from "@/lib/domain";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const kind = b.kind === "list" ? "list" : "team";
  const ref = String(b.ref ?? "");
  const c = await sb();
  const real = /^(fb|mb):\d{1,9}$/.test(ref);
  if (kind === "team" && !(real ? await realTeam(ref) : SCHOOLS.some((s) => s.id === ref))) return Response.json({ error: "unknown team" }, { status: 400 });
  if (kind === "list") {
    const own = await c.from("lists").select("id").eq("id", Number(ref) || 0).eq("visitor", vid);
    if (!own.data?.length) return Response.json({ error: "unknown list" }, { status: 400 });
  }
  if (b.on) {
    const n = await c.from("follows").select("ref", { count: "exact", head: true }).eq("visitor", vid);
    if ((n.count ?? 0) >= 60) return Response.json({ error: "follow limit reached" }, { status: 400 });
    const w = await c.from("follows").upsert({ visitor: vid, kind, ref }, { onConflict: "visitor,kind,ref", ignoreDuplicates: true });
    if (w.error) throw new Error(w.error.message);
  } else await c.from("follows").delete().eq("visitor", vid).eq("kind", kind).eq("ref", ref);
  return Response.json({ ok: true });
}
