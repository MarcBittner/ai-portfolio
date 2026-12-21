import { q } from "./db";
import { validateFilters, type Filters } from "./filters";
import { memberIds, WITH_CUR, type AthleteCard } from "./queries";

export const LIST_CAP = 12;
export const NOTE_CAP = 300;
export const NOTE_STATUSES = ["evaluating", "contacted", "offered"];

export interface ListView {
  id: number; name: string; filters: Filters; total: number; joined: AthleteCard[]; left: AthleteCard[]; seen_day: number; followed: boolean;
}

export async function listViews(vid: string, day: number): Promise<ListView[]> {
  const lists = await q<{ id: number; name: string; filters: Record<string, unknown>; seen_ids: string[]; seen_day: number }>("SELECT id, name, filters, seen_ids, seen_day FROM lists WHERE visitor = $1 ORDER BY id", [vid]);
  const follows = new Set((await q<{ ref: string }>("SELECT ref FROM follows WHERE visitor = $1 AND kind = 'list'", [vid])).map((f) => f.ref));
  const out: ListView[] = [];
  for (const l of lists) {
    const f = validateFilters(l.filters).filters;
    const now = await memberIds(vid, day, f);
    const seen = new Set(l.seen_ids);
    const nowSet = new Set(now);
    const joinedIds = now.filter((x) => !seen.has(x)).slice(0, 40);
    const leftIds = l.seen_ids.filter((x) => !nowSet.has(x)).slice(0, 40);
    const ids = [...joinedIds, ...leftIds];
    const cards = ids.length ? await q<AthleteCard>(`${WITH_CUR} SELECT p.* FROM p WHERE p.id = ANY($3::text[])`, [vid, day, ids]) : [];
    out.push({
      id: l.id, name: l.name, filters: f, total: now.length, seen_day: l.seen_day, followed: follows.has(String(l.id)),
      joined: cards.filter((c) => joinedIds.includes(c.id)), left: cards.filter((c) => leftIds.includes(c.id)),
    });
  }
  return out;
}

export async function createList(vid: string, day: number, name: string, raw: Record<string, unknown>): Promise<string | null> {
  const clean = name.trim().slice(0, 60);
  if (!clean) return "Give the list a name.";
  const v = validateFilters(raw);
  if (v.rejected.length) return `Filters not accepted: ${v.rejected[0]}`;
  if (!Object.keys(v.filters).length) return "Pick at least one filter before saving a list.";
  const n = (await q<{ n: number }>("SELECT count(*)::int AS n FROM lists WHERE visitor = $1", [vid]))[0].n;
  if (n >= LIST_CAP) return `List limit reached (${LIST_CAP}). Delete one first.`;
  const ids = await memberIds(vid, day, v.filters);
  await q("INSERT INTO lists (visitor, name, filters, seen_ids, seen_day) VALUES ($1, $2, $3::jsonb, $4::jsonb, $5)", [vid, clean, JSON.stringify(v.filters), JSON.stringify(ids), day]);
  return null;
}

export async function markSeen(vid: string, day: number, id: number): Promise<string | null> {
  const rows = await q<{ filters: Record<string, unknown> }>("SELECT filters FROM lists WHERE id = $1 AND visitor = $2", [id, vid]);
  if (!rows.length) return "unknown list";
  const ids = await memberIds(vid, day, validateFilters(rows[0].filters).filters);
  await q("UPDATE lists SET seen_ids = $3::jsonb, seen_day = $4 WHERE id = $1 AND visitor = $2", [id, vid, JSON.stringify(ids), day]);
  return null;
}

export async function deleteList(vid: string, id: number) {
  await q("DELETE FROM lists WHERE id = $1 AND visitor = $2", [id, vid]);
  await q("DELETE FROM follows WHERE visitor = $1 AND kind = 'list' AND ref = $2", [vid, String(id)]);
}

export async function saveNote(vid: string, athleteId: string, status: string, note: string): Promise<string | null> {
  if (!/^a\d{4}$/.test(athleteId) || !(await q("SELECT 1 FROM athletes WHERE id = $1", [athleteId])).length) return "unknown athlete";
  if (status && !NOTE_STATUSES.includes(status)) return "unknown status";
  const n = (await q<{ n: number }>("SELECT count(*)::int AS n FROM notes WHERE visitor = $1", [vid]))[0].n;
  const exists = (await q("SELECT 1 FROM notes WHERE visitor = $1 AND athlete_id = $2", [vid, athleteId])).length > 0;
  if (!exists && n >= NOTE_CAP) return "note limit reached; use Reset";
  if (!status && !note.trim()) await q("DELETE FROM notes WHERE visitor = $1 AND athlete_id = $2", [vid, athleteId]);
  else
    await q("INSERT INTO notes (visitor, athlete_id, status, note) VALUES ($1, $2, $3, $4) ON CONFLICT (visitor, athlete_id) DO UPDATE SET status = EXCLUDED.status, note = EXCLUDED.note", [vid, athleteId, status || null, note.trim().slice(0, 500)]);
  return null;
}
