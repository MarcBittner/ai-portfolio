import { saveNote } from "@/lib/lists";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  const err = await saveNote(vid, String(b.athlete_id ?? ""), String(b.status ?? ""), String(b.note ?? ""));
  return err ? Response.json({ error: err }, { status: 400 }) : Response.json({ ok: true });
}
