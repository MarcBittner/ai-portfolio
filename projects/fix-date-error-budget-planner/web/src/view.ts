import type { Option, Plan, Row, Week } from "./types";

export const RANKS: Record<string, string> = {
  exploited: "Security, in active use", high: "Security, high", moderate: "Security, moderate", low: "Security, low",
  promised: "Promised to client", reliability: "Reliability",
};

const place = (r: Row) => (r.day_label ? `on ${r.day_label}` : "not in the plan");

/** What a reader must know after a step: which changes moved, came in or fell out. */
export function moves(before: Plan, after: Plan): string[] {
  const old = new Map(before.changes.map((r) => [r.id, r]));
  const out: string[] = [];
  for (const r of after.changes) {
    const was = old.get(r.id);
    if (!was) { out.push(`${r.title}: new, ${place(r)}.`); continue; }
    const off = (x: Row) => x.state === "late" || x.state === "missed";
    if (off(was) && !off(r)) out.push(`${r.title}: now makes its date, ${place(r)}.`);
    else if (!off(was) && off(r)) out.push(`${r.title}: now misses its date (${r.due_label}), ${place(r)}.`);
    else if (was.day !== r.day) out.push(`${r.title}: was ${place(was)}, now ${place(r)}.`);
    else if (was.engineer !== r.engineer) out.push(`${r.title}: ${was.engineer} hands over to ${r.engineer}.`);
  }
  for (const r of before.changes) if (!after.changes.some((x) => x.id === r.id)) out.push(`${r.title}: removed.`);
  return out;
}

/** Steps that do not help, grouped by the reason, so that twelve lines become one or two. */
export function dead(options: Option[]): { effect: string; labels: string[] }[] {
  const by = new Map<string, string[]>();
  for (const o of options.filter((x) => !x.helps)) by.set(o.effect, [...(by.get(o.effect) ?? []), o.label]);
  return [...by].map(([effect, labels]) => ({ effect, labels }));
}

const HEAD = ["id", "client", "title", "rank", "date", "downtime", "hours", "shares_restart", "prevents"] as const;

export function toCsv(week: Week): string {
  const cell = (v: unknown) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n;\t]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  };
  return [HEAD.join(","), ...week.changes.map((c) => HEAD.map((h) => cell(c[h])).join(","))].join("\n");
}

/** A saved week from this browser, or null when it is missing or not a week. */
export function reopen(text: string | null): Week | null {
  try {
    const w = JSON.parse(text ?? "");
    return w && typeof w.start === "string" && [w.clients, w.engineers, w.changes, w.incidents].every(Array.isArray)
      ? (w as Week) : null;
  } catch {
    return null;
  }
}

/** Extra windows are kept as day numbers, so they move when the first day of the plan moves. */
export function restart(week: Week, oldStart: string): Week {
  const by = Math.round((Date.parse(week.start) - Date.parse(oldStart)) / 86_400_000);
  if (!by) return week;
  return { ...week, clients: week.clients.map((c) => ({ ...c, extra_days: c.extra_days.map((d) => d - by).filter((d) => d >= 0 && d < 14) })) };
}

/** A client leaves with its changes, its outages and the access to it. */
export function withoutClient(week: Week, id: string): Week {
  return { ...week, clients: week.clients.filter((c) => c.id !== id), changes: week.changes.filter((c) => c.client !== id),
    incidents: week.incidents.filter((x) => x.client !== id),
    engineers: week.engineers.map((e) => ({ ...e, access: e.access.filter((a) => a !== id) })) };
}

export function newId(taken: string[], letter: string): string {
  let n = 1;
  while (taken.includes(`${letter}${n}`)) n += 1;
  return `${letter}${n}`;
}
