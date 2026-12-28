import { decide, reviewQueue, undo } from "@/lib/review";
import { log } from "@/lib/store";
import { ctx } from "@/lib/ui";
import { suggest } from "@/lib/suggest";
import { viewFrom } from "@/lib/view";

async function note(record: string, text: (name: (id: string) => string) => string) {
  const c = await ctx();
  const item = (await reviewQueue(c.vid, c.day)).find((i) => i.record_id === record);
  if (!item) return;
  const name = (id: string) => { const a = item.candidates.find((x) => x.athlete_id === id)?.card; return a ? `${a.first} ${a.last}` : "a player"; };
  await log(c, "You", "review", `${String(item.fields.first)} ${String(item.fields.last)}, ${item.dest_name}: ${text(name)}.`, record);
}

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
    await note(record, () => "you took your decision back");
    return Response.json({ ok: true });
  }
  if (b.action === "approve" || b.action === "reject") {
    const who = b.action === "approve" ? String(b.athlete_id ?? "") : null;
    const err = await decide(vid, day, record, who);
    if (!err) await note(record, (name) => (who ? `you linked the listing to ${name(who)}` : "you said it is none of the players offered"));
    return err ? Response.json({ error: err }, { status: 400 }) : Response.json({ ok: true });
  }
  return Response.json({ error: "unknown action" }, { status: 400 });
}
