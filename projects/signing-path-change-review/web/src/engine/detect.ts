import { glob } from "./glob";
import { arr, str, type Obj } from "./input";
import type { Coverage, Edge, Hop, LogEvent, Rule } from "./types";

export const COVER: Record<Coverage, string> = {
  fires: "a rule pages",
  excluded: "rule skips this actor",
  "not-collected": "log not collected",
  unwatched: "no rule",
};

export const matches = (event: LogEvent, fields: Obj) =>
  Object.entries(fields).every(([field, wanted]) => event[field] !== undefined && arr(wanted).some((w) => glob(str(w), String(event[field]))));

const excluded = (event: LogEvent, rule: Rule) => rule.unless.some((u) => Object.keys(u).length > 0 && matches(event, u));

/** The events a rule would page on. A paired event (an approval) accounts for one signature and no more. */
export function alerts(rule: Rule, events: LogEvent[]): LogEvent[] {
  const used = new Set<LogEvent>();
  const out: LogEvent[] = [];
  const ordered = [...events].sort((a, b) => Number(a.minute ?? 0) - Number(b.minute ?? 0));
  for (const event of ordered) {
    if (event.source !== rule.source || !matches(event, rule.match) || excluded(event, rule)) continue;
    const w = rule.without;
    if (w) {
      const at = Number(event.minute ?? 0);
      const pair = ordered.find((p) => p.source === w.source && !used.has(p) && matches(p, w.match) && Number(p.minute) <= at && at - Number(p.minute) <= w.minutes);
      if (pair) {
        used.add(pair);
        continue;
      }
    }
    out.push(event);
  }
  return out;
}

export function cover(edge: Edge, rules: Rule[], logs: Set<string>, history: LogEvent[]): Hop {
  const now = history.reduce((latest, e) => Math.max(latest, Number(e.minute) || 0), 0) + 1;
  const found: Record<Exclude<Coverage, "unwatched">, Set<string>> = { fires: new Set(), "not-collected": new Set(), excluded: new Set() };
  for (const rule of rules) {
    for (const raw of edge.events) {
      const event: LogEvent = { ...raw, minute: now };
      if (event.source !== rule.source || !matches(event, rule.match)) continue;
      if (!logs.has(rule.source) || (rule.without && !logs.has(rule.without.source))) found["not-collected"].add(rule.id);
      else if (alerts(rule, [...history, event]).includes(event)) found.fires.add(rule.id);
      else found.excluded.add(rule.id);
    }
  }
  const status = (["fires", "not-collected", "excluded"] as const).find((s) => found[s].size) ?? "unwatched";
  return { ...edge, coverage: { status, ruleIds: status === "unwatched" ? [] : [...found[status]] } };
}
