import type { Db } from "../pipeline/db.ts";
import { resetNight } from "../pipeline/night.ts";

/** All visitors share one night. Who starts a run keeps it until it ends or until this long after they left. */
export const OWNER_GONE_MS = 15_000;
/** A finished night that nobody has looked at for this long is put back for the next visitor. */
export const FRESH_AFTER_MS = 180_000;

const KEEP = 500;
const g = globalThis as { lessonVisitors?: Map<string, number> };
const seen = () => (g.lessonVisitors ??= new Map());

/** Every open page asks for the state again and again, so the last question says who is still here. */
export function sawVisitor(visitor: string, now = Date.now()) {
  if (!visitor) return;
  const m = seen();
  m.delete(visitor);
  m.set(visitor, now);
  if (m.size > KEEP) m.delete(m.keys().next().value!);
}
export const isHere = (visitor: string, now = Date.now()) => now - (seen().get(visitor) ?? -Infinity) < OWNER_GONE_MS;
export const visitorId = (x: unknown) => String(x ?? "").replace(/[^a-z0-9-]/gi, "").slice(0, 64);

/** Called when the page is opened. A reload keeps the run, because its visitor was here a moment ago. */
export async function freshStart(db: Db, now = Date.now()): Promise<boolean> {
  const { rows } = await db.query("select finished_at is not null as finished from night where id = 1");
  if (!rows[0]?.finished || now - Math.max(0, ...seen().values()) < FRESH_AFTER_MS) return false;
  await resetNight(db, { start: false });
  return true;
}
