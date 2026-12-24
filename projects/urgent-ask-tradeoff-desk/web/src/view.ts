import type { Item, Person, Plan, Row } from "./types";

const DAY = 86_400_000;
const time = (iso: string) => Date.parse(`${iso}T00:00:00Z`);

export function day(iso: string | null): string {
  if (!iso || Number.isNaN(time(iso))) return "no date";
  return new Date(time(iso)).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

/** Where a date sits on the track, in percent. Dates outside the plan stick to its edge. */
export function spot(iso: string, start: string, end: string): number {
  const p = ((time(iso) - time(start)) / (time(end) - time(start))) * 100;
  return Math.round(Math.min(100, Math.max(0, p)) * 10) / 10;
}

export function weeks(start: string, count: number): string[] {
  return Array.from({ length: count }, (_, n) => new Date(time(start) + n * 7 * DAY).toISOString().slice(0, 10));
}

export function mondayOf(iso: string): string {
  const t = time(iso);
  return new Date(t - ((new Date(t).getUTCDay() + 6) % 7) * DAY).toISOString().slice(0, 10);
}

/** A saved plan from an older version or a broken write must not leave the reader with an empty page. */
export function readPlan(text: string | null): Plan | null {
  try {
    const p = JSON.parse(text ?? "null");
    const lists = [p?.people, p?.items, p?.freezes, p?.holidays, p?.pairings, p?.partners];
    const whole = lists.every(Array.isArray) && typeof p.start === "string"
      && p.items.every((i: Item) => Array.isArray(i?.tasks)) && p.people.every((x: Person) => x?.skills && x.out && x.oncall);
    return whole ? p : null;
  } catch {
    return null;
  }
}

export function shift(items: Item[], id: string, by: -1 | 1): Item[] {
  const from = items.findIndex((i) => i.id === id);
  const to = from + by;
  if (from < 0 || to < 0 || to >= items.length) return items;
  const next = [...items];
  [next[from], next[to]] = [next[to], next[from]];
  return next;
}

export type WeekKind = "working" | "oncall" | "out";

export function weekKind(p: Person, week: string): WeekKind {
  return p.out.includes(week) ? "out" : p.oncall.includes(week) ? "oncall" : "working";
}

export function setWeek(p: Person, week: string, kind: WeekKind): Person {
  const without = (list: string[]) => list.filter((w) => w !== week);
  return {
    ...p,
    out: kind === "out" ? [...without(p.out), week].sort() : without(p.out),
    oncall: kind === "oncall" ? [...without(p.oncall), week].sort() : without(p.oncall),
  };
}

/** Takes an item out together with everything that points at it, so the plan stays valid. */
export function removeItem(plan: Plan, id: string): Plan {
  const gone = plan.items.find((i) => i.id === id);
  if (!gone) return plan;
  const ids = new Set([id, ...gone.tasks.map((t) => t.id)]);
  return {
    ...plan,
    partners: plan.partners.filter((p) => p.item !== id),
    items: plan.items.filter((i) => i.id !== id).map((i) => ({
      ...i, tasks: i.tasks.map((t) => ({ ...t, after: t.after.filter((a) => !ids.has(a)) })),
    })),
  };
}

export function removePerson(plan: Plan, id: string): Plan {
  return {
    ...plan,
    people: plan.people.filter((p) => p.id !== id),
    pairings: plan.pairings.filter((p) => p.mentor !== id && p.learner !== id),
    items: plan.items.map((i) => ({
      ...i, tasks: i.tasks.map((t) => (t.assignee === id ? { ...t, assignee: null } : t)),
    })),
  };
}

export function outcome(r: Row): string {
  switch (r.status) {
    case "held": return "Holds";
    case "late": return `${r.late_days} working day${r.late_days === 1 ? "" : "s"} late`;
    case "blocked": return "No ship date";
    case "paused": return "Paused";
    case "beyond": return "After this plan";
  }
}

export function freshId(taken: Iterable<string>, stem: string): string {
  const used = new Set(taken);
  let n = 1;
  while (used.has(`${stem}-${n}`) || [...used].some((u) => u.startsWith(`${stem}-${n}-`))) n++;
  return `${stem}-${n}`;
}
