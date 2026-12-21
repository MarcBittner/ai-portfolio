import { admin, sb } from "./db";
import { dbFailure, HttpError } from "./errors";

export const SESSION_TTL_MS = 6 * 3600 * 1000;
const touched = new Map<string, number>();
const UUID = /^[a-f0-9-]{36}$/;

function checked(vid: string) {
  if (!UUID.test(vid)) throw new HttpError(401, "No visitor session. Reload the page.");
}

export async function touchVisitor(vid: string): Promise<void> {
  checked(vid);
  const now = Date.now();
  if (now - (touched.get(vid) ?? 0) < 30000) return;
  touched.set(vid, now);
  await (await sb()).from("visitors").update({ seen_at: now }).eq("id", vid);
}

export async function ensureVisitor(vid: string): Promise<void> {
  checked(vid);
  const now = Date.now();
  const c = await sb();
  const { data, error } = await c.from("visitors").select("id").eq("id", vid).maybeSingle();
  if (error) throw dbFailure("visitors", error);
  if (data) {
    await touchVisitor(vid);
    return;
  }
  const ins = await c.from("visitors").upsert({ id: vid, created_at: now, seen_at: now }, { onConflict: "id", ignoreDuplicates: true });
  if (ins.error) throw dbFailure("visitors", ins.error);
  touched.set(vid, now);
}

let lastEvict = 0;

export async function evict(force = false) {
  const now = Date.now();
  if (!force && now - lastEvict < 60000) return;
  lastEvict = now;
  const { error } = await admin().rpc("rs_evict", { p_ttl_ms: SESSION_TTL_MS });
  if (error) throw dbFailure("rs_evict", error);
  for (const [id, t] of touched) if (now - t > SESSION_TTL_MS) touched.delete(id);
}

export async function visitorCount(): Promise<number> {
  const r = await admin().from("visitors").select("id", { count: "exact", head: true });
  return r.count ?? 0;
}
