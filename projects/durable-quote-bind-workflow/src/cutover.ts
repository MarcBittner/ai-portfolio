import { createHash } from "node:crypto";
import type { PGlite } from "@electric-sql/pglite";
import { find, runOn } from "./scenarios.ts";

const MIX = ["happy", "duplicate", "lost-reply", "happy", "crash", "rejected", "outage", "happy", "declined", "duplicate"];

/** Routing is by a hash of the idempotency key, so a retried request lands on the same path as the first try. */
export function bucket(key: string): number {
  return createHash("sha256").update(key).digest().readUInt16BE(0) % 100;
}

export async function cutover(db: PGlite, percent: number) {
  const pct = Math.max(0, Math.min(100, Math.round(percent)));
  const tally = { legacy: { requests: 0, wrong: 0 }, durable: { requests: 0, wrong: 0 } };
  const wrong: { key: string; path: string; scenario: string; problems: string[] }[] = [];
  for (let i = 0; i < 20; i++) {
    const key = `bind-${String(i + 1).padStart(3, "0")}`;
    const path = bucket(key) < pct ? "durable" : "legacy";
    const s = find(MIX[i % MIX.length])!;
    const o = await runOn(db, path, s, undefined, key);
    tally[path].requests++;
    if (!o.pass) {
      tally[path].wrong++;
      wrong.push({ key, path, scenario: s.title, problems: o.problems });
    }
  }
  return { percent: pct, tally, wrong };
}
