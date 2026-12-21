import { createList, deleteList, markSeen } from "@/lib/lists";
import { viewFrom } from "@/lib/view";

export async function POST(req: Request) {
  const { vid, day } = await viewFrom(req);
  const b = await req.json().catch(() => ({}));
  let err: string | null = null;
  if (b.action === "create") err = await createList(vid, day, String(b.name ?? ""), b.filters && typeof b.filters === "object" ? b.filters : {});
  else if (b.action === "seen") err = await markSeen(vid, day, Number(b.id) || 0);
  else if (b.action === "delete") await deleteList(vid, Number(b.id) || 0);
  else err = "unknown action";
  return err ? Response.json({ error: err }, { status: 400 }) : Response.json({ ok: true });
}
