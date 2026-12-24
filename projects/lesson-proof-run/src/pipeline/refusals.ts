import type { Db } from "./db.ts";
import { hashOf } from "./steps.ts";

export type Attempt = { title: string; sql: string; refused: boolean; message: string; hint: string | null; code: string | null };

const INSERT = "insert into lesson (id, child_id, due_at, body) values ('by-hand', 1, now(), $1)";
const PROOF = "insert into proof (text_hash, verdict, engine, lines, wrong, not_checked, report) values ($1, $2, 'by hand', 1, $3, 0, '{}')";
const PUBLISH = "update lesson set status = 'published' where id = 'by-hand'";

/** Sends three updates by hand that should not work. Each runs in its own transaction, which is always rolled back. */
export async function tryToPublish(db: Db): Promise<Attempt[]> {
  const text = "6 × 8 = 48";
  const cases: { title: string; proof?: [string, string, number]; edit?: string }[] = [
    { title: "No proof at all" },
    { title: "The proof failed", proof: [hashOf(text), "failed", 1] },
    { title: "The proof is for an older text", proof: [hashOf(text), "passed", 0], edit: "6 × 8 = 46" },
  ];
  const out: Attempt[] = [];
  for (const c of cases) {
    const t = await db.connect();
    const sql = c.edit ? `update lesson set body = '${c.edit}', status = 'published' where id = 'by-hand'` : PUBLISH;
    try {
      await t.query("begin");
      await t.query(INSERT, [text]);
      if (c.proof) await t.query(PROOF, c.proof);
      await t.query(sql);
      out.push({ title: c.title, sql, refused: false, message: "The database accepted it.", hint: null, code: null });
    } catch (e) {
      const x = e as { message: string; hint?: string; code?: string };
      out.push({ title: c.title, sql, refused: true, message: x.message, hint: x.hint ?? null, code: x.code ?? null });
    } finally {
      await t.query("rollback");
      t.release();
    }
  }
  return out;
}

export type FamilyLesson = { id: string; child_id: number; body: string; published_at: Date };

/** Reads every lesson the row level security lets this user see. The query itself names no child. */
export async function readAsFamily(db: Db, user: string): Promise<FamilyLesson[]> {
  const t = await db.connect();
  try {
    await t.query("begin read only");
    await t.query("select set_config('request.jwt.claims', $1, true)", [JSON.stringify({ sub: user, role: "authenticated" })]);
    await t.query("set local role authenticated");
    return (await t.query("select id, child_id, body, published_at from lesson order by id")).rows;
  } finally {
    await t.query("rollback");
    t.release();
  }
}
