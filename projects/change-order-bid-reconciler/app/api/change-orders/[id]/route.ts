import { db, state } from "@/lib/db";
import { body, fail, noteFrom } from "@/lib/http";

export async function POST(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  const data = await body(req);
  const decision = data.decision;
  const reason = noteFrom(data.reason);
  if (!Number.isInteger(id) || (decision !== "approved" && decision !== "rejected")) return fail(400, "Unknown decision.");
  if (decision === "rejected" && reason.length < 5) return fail(422, "Say why you are rejecting it.");
  const { count } = await db.changeOrder.updateMany({
    where: { id, status: "pending" },
    data: { status: decision, reason: reason || null, decidedAt: new Date() },
  });
  if (!count) return fail(409, "That change order has already been decided.");
  return Response.json(await state());
}
