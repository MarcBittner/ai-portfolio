import { db, state } from "@/lib/db";
import { body, fail, noteFrom } from "@/lib/http";
import { check } from "@/lib/reader";

export async function POST(req: Request) {
  const data = await body(req);
  const note = noteFrom(data.note);
  const verdict = check(note, { code: String(data.code), quantity: Number(data.quantity) }, await db.bidLine.findMany());
  if (!verdict.ok) return fail(422, verdict.reason);
  if ((await db.changeOrder.count()) >= 50) return fail(409, "The sample job is full. Press Reset sample job.");
  await db.changeOrder.create({
    data: { code: verdict.code, quantity: verdict.quantity, note, readBy: String(data.readBy ?? "").slice(0, 200) },
  });
  return Response.json(await state(), { status: 201 });
}
