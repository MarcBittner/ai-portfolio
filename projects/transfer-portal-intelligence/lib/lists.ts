import { sb } from "./db";
import { validateFilters, type Filters } from "./filters";
import { cardsByIds, memberIds, ok, type AthleteCard } from "./queries";

export const LIST_CAP = 12;
export const NOTE_CAP = 300;
export const NOTE_STATUSES = ["evaluating", "contacted", "offered"];

export interface ListView {
  id: number; name: string; filters: Filters; total: number; joined: AthleteCard[]; left: AthleteCard[]; seen_day: number; followed: boolean;
}

export async function listViews(vid: string, day: number): Promise<ListView[]> {
  const c = await sb();
  const lists = await c.from("lists").select("id, name, filters, seen_ids, seen_day").eq("visitor", vid).order("id").then(ok<{ id: number; name: string; filters: Record<string, unknown>; seen_ids: string[]; seen_day: number }>);
  const follows = new Set((await c.from("follows").select("ref").eq("visitor", vid).eq("kind", "list").then(ok<{ ref: string }>)).map((f) => f.ref));
  const out: ListView[] = [];
  for (const l of lists) {
    const f = validateFilters(l.filters).filters;
    const now = await memberIds(vid, day, f);
    const seen = new Set(l.seen_ids);
    const nowSet = new Set(now);
    const joinedIds = now.filter((x) => !seen.has(x)).slice(0, 40);
    const leftIds = l.seen_ids.filter((x) => !nowSet.has(x)).slice(0, 40);
    const cards = await cardsByIds(day, [...joinedIds, ...leftIds]);
    out.push({
      id: l.id, name: l.name, filters: f, total: now.length, seen_day: l.seen_day, followed: follows.has(String(l.id)),
      joined: cards.filter((x) => joinedIds.includes(x.id)), left: cards.filter((x) => leftIds.includes(x.id)),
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
  const c = await sb();
  const n = await c.from("lists").select("id", { count: "exact", head: true }).eq("visitor", vid);
  if ((n.count ?? 0) >= LIST_CAP) return `List limit reached (${LIST_CAP}). Delete one first.`;
  const ids = await memberIds(vid, day, v.filters);
  const w = await c.from("lists").insert({ visitor: vid, name: clean, filters: v.filters, seen_ids: ids, seen_day: day });
  if (w.error) throw new Error(w.error.message);
  return null;
}

export async function markSeen(vid: string, day: number, id: number): Promise<string | null> {
  const c = await sb();
  const rows = await c.from("lists").select("filters").eq("id", id).eq("visitor", vid).then(ok<{ filters: Record<string, unknown> }>);
  if (!rows.length) return "unknown list";
  const ids = await memberIds(vid, day, validateFilters(rows[0].filters).filters);
  const w = await c.from("lists").update({ seen_ids: ids, seen_day: day }).eq("id", id).eq("visitor", vid);
  if (w.error) throw new Error(w.error.message);
  return null;
}

export async function deleteList(vid: string, id: number) {
  const c = await sb();
  await c.from("lists").delete().eq("id", id).eq("visitor", vid);
  await c.from("follows").delete().eq("visitor", vid).eq("kind", "list").eq("ref", String(id));
}

export async function saveNote(vid: string, athleteId: string, status: string, note: string): Promise<string | null> {
  if (!/^a\d{4}$/.test(athleteId)) return "unknown athlete";
  const c = await sb();
  if (!(await c.from("athletes").select("id").eq("id", athleteId).then(ok)).length) return "unknown athlete";
  if (status && !NOTE_STATUSES.includes(status)) return "unknown status";
  const n = (await c.from("notes").select("athlete_id", { count: "exact", head: true }).eq("visitor", vid)).count ?? 0;
  const exists = (await c.from("notes").select("athlete_id").eq("visitor", vid).eq("athlete_id", athleteId).then(ok)).length > 0;
  if (!exists && n >= NOTE_CAP) return "note limit reached; use Reset";
  if (!status && !note.trim()) await c.from("notes").delete().eq("visitor", vid).eq("athlete_id", athleteId);
  else {
    const w = await c.from("notes").upsert({ visitor: vid, athlete_id: athleteId, status: status || null, note: note.trim().slice(0, 500) }, { onConflict: "visitor,athlete_id" });
    if (w.error) throw new Error(w.error.message);
  }
  return null;
}
