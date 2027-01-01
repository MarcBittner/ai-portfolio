import { addDays, type Db } from "./data";
import { compile } from "./evaluate";
import type { Query } from "./lang";
import { everyone } from "./proof";
import type { Trigger } from "./samples";

export type Call = { date: string; id: string; name: string; kind: "do" | "undo"; needless: boolean; reason: string };
export type Track = { id: string; name: string; days: { listed: boolean; on: boolean; calls: number }[] };
export type Run = {
  dates: string[];
  calls: Call[];
  /** Calls for somebody whose action was already in force. */
  needless: number;
  stuck: { id: string; from: string; days: number }[];
  tracks: Track[];
};

export const RUN_DAYS = 30;

/** Runs the workflow once a day for 30 days on the dated changes in the tables. */
export function runWorkflow(query: Query, db: Db, start: string, trigger: Trigger): Run {
  const compiled = compile(query, db);
  const dates = Array.from({ length: RUN_DAYS }, (_, i) => addDays(start, i));
  const calls: Call[] = [];
  const tracks = new Map<string, Track>();
  const on = new Set<string>();
  let before = new Set<string>();
  for (const [d, date] of dates.entries()) {
    const now = new Set<string>();
    for (const p of everyone(compiled, date)) {
      if (!p.listed && !before.has(p.id) && !on.has(p.id)) continue;
      const first = calls.length;
      if (p.listed) {
        now.add(p.id);
        const joined = !before.has(p.id);
        if (trigger === "every-day" || joined) {
          for (let r = 0; r < p.rows; r++) {
            const needless = on.has(p.id);
            const reason = r > 0 ? "the same person again, second row" : joined ? "joined the list" : "still on the list";
            calls.push({ date, id: p.id, name: p.name, kind: "do", needless, reason });
            on.add(p.id);
          }
        }
      } else if (trigger === "on-join-undo" && on.has(p.id)) {
        calls.push({ date, id: p.id, name: p.name, kind: "undo", needless: false, reason: "left the list" });
        on.delete(p.id);
      }
      let track = tracks.get(p.id);
      if (!track) {
        track = { id: p.id, name: p.name, days: dates.map(() => ({ listed: false, on: false, calls: 0 })) };
        tracks.set(p.id, track);
      }
      track.days[d] = { listed: p.listed, on: on.has(p.id), calls: calls.length - first };
    }
    before = now;
  }
  const stuck = [...tracks.values()].flatMap((t) => {
    const wrong = t.days.flatMap((x, i) => (x.on && !x.listed ? [i] : []));
    return wrong.length ? [{ id: t.id, from: dates[wrong[0]], days: wrong.length }] : [];
  });
  return { dates, calls, needless: calls.filter((c) => c.needless).length, stuck, tracks: [...tracks.values()] };
}
