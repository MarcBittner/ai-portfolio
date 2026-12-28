import { LAST_DAY } from "./domain";
import { admin, rpc, sb } from "./db";

export const SESSION_CAP = 2000;
/** Somebody who has just arrived has opened one page, exactly like a crawler. Nobody is removed for lack of room before this. */
export const SAFE_MS = 3 * 3600 * 1000;
export const SESSION_TTL_MS = 6 * 3600 * 1000;
const touched = new Map<string, number>();
const UUID = /^[a-f0-9-]{36}$/;

export async function ensureVisitor(vid: string): Promise<{ day: number }> {
  if (!UUID.test(vid)) throw new Error("bad visitor id");
  const now = Date.now();
  const c = await sb();
  const { data, error } = await c.from("visitors").select("day").eq("id", vid).maybeSingle();
  if (error) throw new Error(error.message);
  if (data) {
    if (now - (touched.get(vid) ?? 0) > 30000) {
      touched.set(vid, now);
      await c.from("visitors").update({ seen_at: now }).eq("id", vid);
    }
    return { day: data.day };
  }
  const ins = await c.from("visitors").upsert({ id: vid, day: 1, created_at: now, seen_at: now }, { onConflict: "id", ignoreDuplicates: true });
  if (ins.error) throw new Error(ins.error.message);
  touched.set(vid, now);
  void evict().catch(() => {});
  return { day: 1 };
}

let lastEvict = 0;

// Checks and crawlers keep no cookie, so each of their requests is a new visitor that never returns. They go first.
export function surplus(all: { id: string; created_at: number; seen_at: number }[], cap = SESSION_CAP, now = Date.now()): string[] {
  const back = (v: { created_at: number; seen_at: number }) => Number(v.seen_at > v.created_at);
  return [...all].sort((a, b) => back(b) - back(a) || b.seen_at - a.seen_at).slice(cap).filter((v) => now - v.seen_at > SAFE_MS).map((v) => v.id);
}

export async function evict(force = false) {
  const now = Date.now();
  if (!force && now - lastEvict < 60000) return;
  lastEvict = now;
  const a = admin();
  const stale = await a.from("visitors").select("id").lt("seen_at", now - SESSION_TTL_MS).limit(500);
  const all = await a.from("visitors").select("id, created_at, seen_at");
  const ids = new Set([...(stale.data ?? []).map((x: { id: string }) => x.id), ...surplus(all.data ?? [])]);
  for (const id of ids) {
    await a.auth.admin.deleteUser(id);
    touched.delete(id);
  }
  const page = await a.auth.admin.listUsers({ page: 1, perPage: 200 });
  const keep = new Set((await a.from("visitors").select("id")).data?.map((x: { id: string }) => x.id) ?? []);
  for (const u of page.data?.users ?? []) {
    if (u.is_anonymous && !keep.has(u.id) && now - Date.parse(u.created_at) > 15 * 60000) await a.auth.admin.deleteUser(u.id);
  }
}

export async function advanceDay(_vid: string): Promise<number> {
  return Number(await rpc<number | null>("tpi_advance", { p_max: LAST_DAY })) || 1;
}

export async function resetVisitor(_vid: string) {
  await rpc("tpi_reset");
}

export async function visitorCount(): Promise<number> {
  const r = await admin().from("visitors").select("id", { count: "exact", head: true });
  return r.count ?? 0;
}
