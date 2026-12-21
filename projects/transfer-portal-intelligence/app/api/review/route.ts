import { decide, undo } from "@/lib/review";
import { suggest } from "@/lib/suggest";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid, day } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const record = String(b.record_id ?? "");
  if (b.action === "ask") {
    const s = await suggest(record, vid);
    return s ? Response.json(s) : Response.json({ error: "unknown review item" }, { status: 404 });
  }
  if (b.action === "undo") {
    await undo(vid, record);
    return Response.json({ ok: true });
  }
  if (b.action === "approve" || b.action === "reject") {
    const err = await decide(vid, day, record, b.action === "approve" ? String(b.athlete_id ?? "") : null);
    return err ? Response.json({ error: err }, { status: 400 }) : Response.json({ ok: true });
  }
  return Response.json({ error: "unknown action" }, { status: 400 });
}
