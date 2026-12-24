import { WINDOW, type UsageRow } from "../evidence.ts";
import { everything, type Universe } from "../grants.ts";
import { handleCall } from "../gateway/handle.ts";
import { MemStore } from "../platform/memstore.ts";
import type { AuditRow, Platform } from "../platform/store.ts";
import { seedPlatform } from "./company.ts";
import { KEYS, programs, type Program, type Turn } from "./programs.ts";

const HOUR = 3_600_000;
export interface History { keys: string[]; usage: UsageRow[]; audit: AuditRow[]; platform: Platform; universe: Universe; calls: number }

/** The callers run through 90 days against the same code that serves live calls. Only the clock is fast. */
export async function runHistory(org = "template", window: { start: number; end: number } = WINDOW): Promise<History> {
  const store = new MemStore();
  seedPlatform(store, org);
  const usage = new Map<string, UsageRow>(), memory = new Map<Program, Turn["memory"]>(programs.map((p) => [p, {}]));
  let calls = 0;
  for (let day = window.start; day < window.end; day += 24 * HOUR) {
    const due = programs.flatMap((p) => p.timetable(new Date(day)).map((minute, i) => ({ p, minute, i }))).sort((a, b) => a.minute - b.minute);
    for (const { p, minute, i } of due) {
      const now = day + minute * 60_000, mem = memory.get(p)!;
      if (p.key === "security-ops" && i === 1) mem.open = "rotate";
      await p.run({
        memory: mem, jobChanged: false,
        async send(op) {
          const credential = { org, keyId: `${org}.${p.key}`, keyName: p.key, grants: everything, shadow: null, epoch: 1, state: "everything" as const, via: "key" as const };
          const r = await handleCall({ credential, query: op.query, variables: op.variables ?? {}, agent: p.agent, now, listAgeMs: 0 }, store);
          if (r.body.errors) throw new Error(`${p.key}: ${r.body.errors[0]!.message}`);
          calls++;
          const rec = r.record!, hour = Math.floor(now / HOUR) * HOUR, k = `${rec.key}|${rec.agent}|${hour}|${rec.shape.id}`;
          const row = usage.get(k);
          if (row) row.calls++; else usage.set(k, { key: rec.key, agent: rec.agent, hour, calls: 1, shape: rec.shape });
          return { ok: true, data: r.body.data };
        },
      });
    }
  }
  const { platform, audit } = store.org(org);
  return { keys: KEYS, usage: [...usage.values()], audit, platform, universe: platform.universe(), calls };
}
