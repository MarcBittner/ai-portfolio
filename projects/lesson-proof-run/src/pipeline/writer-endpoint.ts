import type { Db } from "./db.ts";
import { storedCore, storedRepair, storedTheme } from "./stored.ts";
import type { StoredAnswer, WriterRequest } from "./writer.ts";

/** Answers a writer request from the stored files. Waits a little, so that a run can be watched and stopped half way. */
export async function answerStored(db: Db, r: WriterRequest, waitMs: number): Promise<{ status: number; body: unknown }> {
  const { rows } = await db.query("select writer_down from night where id = 1");
  if (rows[0]?.writer_down) return { status: 424, body: { error: "The writer is down." } };
  let answer: StoredAnswer;
  try {
    answer = r.kind === "core" ? storedCore(r.core) : r.kind === "theme" ? { lines: storedTheme(r.id).lines } : { lines: storedRepair(r.subject, r.try) };
  } catch {
    return { status: 422, body: { error: "There is no stored answer for this request." } };
  }
  await new Promise((f) => setTimeout(f, waitMs));
  return { status: 200, body: answer };
}
