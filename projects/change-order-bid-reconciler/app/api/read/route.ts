import { db, state } from "@/lib/db";
import { body, fail, noteFrom } from "@/lib/http";
import { gateway } from "@/lib/llm";
import { readNote } from "@/lib/reader";

export async function POST(req: Request) {
  const note = noteFrom((await body(req)).note);
  if (!note) return fail(400, "Write a field note first.");
  await state();
  return Response.json(await readNote(note, await db.bidLine.findMany(), gateway()));
}
