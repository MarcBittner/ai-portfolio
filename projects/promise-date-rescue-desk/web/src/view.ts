import type { Away, Plan, Review, Saved } from "./types";

const DAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function day(iso: string | null): string {
  if (!iso) return "later than this plan looks";
  const d = new Date(iso + "T00:00:00Z");
  return `${DAY[d.getUTCDay()]} ${d.getUTCDate()} ${MONTH[d.getUTCMonth()]}`;
}

export const days = (n: number) => `${n} ${Math.abs(n) === 1 ? "day" : "days"}`;

/** All runs in time is still a forecast, not a certainty. */
export const percent = (n: number) => (n >= 100 ? ">99%" : n <= 0 ? "<1%" : `${n}%`);

/** Today by the visitor's own calendar, or the Monday after a weekend. */
export function firstWorkday(now: Date): string {
  const d = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
  while (d.getUTCDay() % 6 === 0) d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

export const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Back to the sample; a plan that differs from it can still be brought back with undo. */
export const withSample = (now: Saved | null, sample: Plan): Saved => ({
  plan: sample, promise: null,
  past: !now ? [] : same(now.plan, sample) ? now.past : [...now.past, now.plan].slice(-20),
});

/** Past lateness in one line: how often late, and by how much at worst. */
export function record(late: number[], source: string): string {
  if (source === "default") return "fewer than 4 past handovers, so a cautious default is used";
  const over = late.filter((n) => n > 0).length;
  return over === 0 ? `on time in all ${late.length} past handovers` : `late in ${over} of ${late.length} past handovers, by up to ${days(Math.max(...late))}`;
}

/** Shared time axis for the promise strips, in calendar days from the first date. */
export function axis(review: Review, today: string): (iso: string | null) => number {
  const at = (iso: string) => Date.parse(iso + "T00:00:00Z");
  const ends = review.promises.flatMap((p) => [p.due, p.late ?? p.due]).map(at);
  const from = at(today), to = Math.max(...ends, from + 7 * 864e5) + 3 * 864e5;
  return (iso) => (iso ? Math.max(0, Math.min(100, ((at(iso) - from) / (to - from)) * 100)) : 100);
}

export const newId = (taken: string[], prefix: string) => {
  let n = taken.length + 1;
  while (taken.includes(`${prefix}${n}`)) n++;
  return `${prefix}${n}`;
};

/** A new name in the squad table follows through to the work, the rota and the absences. */
export function renamePerson(plan: Plan, index: number, name: string): Plan {
  const old = plan.people[index].name;
  const people = plan.people.map((p, i) => (i === index ? { ...p, name } : p));
  if (!old || plan.people.some((p, i) => i !== index && (p.name === name || p.name === old))) return { ...plan, people };
  const swap = (x: string) => (x === old ? name : x);
  return {
    ...plan, people,
    items: plan.items.map((i) => ({ ...i, owner: swap(i.owner), reviewer: swap(i.reviewer) })),
    support: plan.support.map((s) => ({ ...s, person: swap(s.person) })),
  };
}

/** Removing an item also removes it from the lists of what other items wait for. */
export const removeItem = (plan: Plan, index: number): Plan => {
  const id = plan.items[index].id;
  return { ...plan, items: plan.items.filter((_, i) => i !== index).map((i) => ({ ...i, after: i.after.filter((a) => a !== id) })) };
};

export const removeHandover = (plan: Plan, index: number): Plan => {
  const id = plan.handovers[index].id;
  return { ...plan, handovers: plan.handovers.filter((_, i) => i !== index), items: plan.items.map((i) => (i.handover === id ? { ...i, handover: null } : i)) };
};

export type AwayRow = Away & { person: string };
export const awayRows = (plan: Plan): AwayRow[] => plan.people.flatMap((p) => p.away.map((a) => ({ ...a, person: p.name })));
export const withAway = (plan: Plan, rows: AwayRow[]): Plan => ({
  ...plan, people: plan.people.map((p) => ({ ...p, away: rows.filter((r) => r.person === p.name).map(({ start, end, why }) => ({ start, end, why })) })),
});

export const list = (text: string) => text.split(",").map((x) => x.trim()).filter(Boolean);
