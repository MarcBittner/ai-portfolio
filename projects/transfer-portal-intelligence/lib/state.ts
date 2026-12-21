import { DAYS } from "./domain";
import { q } from "./db";

export const SESSION_CAP = 200;
export const SESSION_TTL_MS = 6 * 3600 * 1000;
const touched = new Map<string, number>();
const UUID = /^[a-f0-9-]{36}$/;

export async function ensureVisitor(vid: string): Promise<{ day: number }> {
  if (!UUID.test(vid)) throw new Error("bad visitor id");
  const now = Date.now();
  const rows = await q<{ day: number }>("SELECT day FROM visitors WHERE id=$1", [vid]);
  if (rows.length) {
    if (now - (touched.get(vid) ?? 0) > 30000) {
      touched.set(vid, now);
      await q("UPDATE visitors SET seen_at=$2 WHERE id=$1", [vid, now]);
    }
    return { day: rows[0].day };
  }
  await q("INSERT INTO visitors (id, day, created_at, seen_at) VALUES ($1, 1, $2, $2) ON CONFLICT DO NOTHING", [vid, now]);
  touched.set(vid, now);
  await evict(vid);
  return { day: 1 };
}

async function purge(ids: string[]) {
  if (!ids.length) return;
  for (const t of ["decisions", "lists", "notes", "follows"]) await q(`DELETE FROM ${t} WHERE visitor = ANY($1::text[])`, [ids]);
  await q("DELETE FROM visitors WHERE id = ANY($1::text[])", [ids]);
  for (const i of ids) touched.delete(i);
}

export async function evict(keep: string) {
  const stale = await q<{ id: string }>("SELECT id FROM visitors WHERE seen_at < $1 AND id <> $2", [Date.now() - SESSION_TTL_MS, keep]);
  await purge(stale.map((x) => x.id));
  const over = await q<{ id: string }>("SELECT id FROM visitors WHERE id <> $1 ORDER BY seen_at DESC OFFSET $2", [keep, SESSION_CAP - 1]);
  await purge(over.map((x) => x.id));
}

export async function advanceDay(vid: string): Promise<number> {
  const rows = await q<{ day: number }>("UPDATE visitors SET day = LEAST(day + 1, $2::int) WHERE id=$1 RETURNING day", [vid, DAYS]);
  return rows[0]?.day ?? 1;
}

export async function resetVisitor(vid: string) {
  for (const t of ["decisions", "lists", "notes", "follows"]) await q(`DELETE FROM ${t} WHERE visitor=$1`, [vid]);
  await q("UPDATE visitors SET day = 1 WHERE id=$1", [vid]);
}

export async function visitorCount(): Promise<number> {
  return (await q<{ n: number }>("SELECT count(*)::int AS n FROM visitors"))[0].n;
}
