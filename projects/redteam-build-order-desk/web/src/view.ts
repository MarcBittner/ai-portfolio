import type { Plan, Result, Stage } from "./types";

export const percent = (x: number) => `${(x * 100).toFixed(1)}%`;

export function move(order: string[], id: string, by: -1 | 1): string[] {
  const from = order.indexOf(id);
  const to = from + by;
  if (from < 0 || to < 0 || to >= order.length) return order;
  const next = [...order];
  [next[from], next[to]] = [next[to], next[from]];
  return next;
}

export const withoutUnknown = (order: string[], builds: { id: string }[]) =>
  order.filter((id) => builds.some((b) => b.id === id));

export function adviceChange(before: Result, now: Result): string {
  if (before.order.join() === now.order.join()) return "";
  const [old, first] = [before.builds[0], now.builds[0]];
  if (!first) return "The advice changed. Now no build helps a report.";
  if (!old) return `The advice changed. Start with ${first.name}.`;
  if (old.id === first.id) return `The advice changed. ${first.name} stays first, the rest of the order is new.`;
  const held = now.hold.find((h) => h.id === old.id);
  return `The advice changed. First was ${old.name}, now it is ${first.name}.` + (held ? ` ${held.name}: ${held.reason}` : "");
}

/** Hours a week that prototypes take from each group until engineering has built them properly. */
export function prototypeCost(plan: Plan): string {
  const stages: Stage[] = ["attack", "run", "grade", "write"];
  return stages.map((s) => ({ who: plan.pools[s].who, h: plan.builds.reduce((a, b) => a + (b.drain[s] ?? 0), 0) }))
    .filter((x) => x.h > 0).map((x) => `${x.who.toLowerCase()} ${+x.h.toFixed(2)} h`).join(", ");
}

export function slack(r: Result): string {
  if (r.slip === null) return "";
  if (r.slip === 0) return "No slack: if every build takes 10% longer, a report is lost.";
  const who = r.kept === 1 ? "The report on time stays" : `The ${r.kept} reports on time stay`;
  return `${who} on time even if every build takes ${r.slip === 100 ? "twice as long" : `${r.slip}% longer`}.`;
}

/** First week from which some engineers are idle in every week that follows. */
export function freeFrom(engineers: number[], busy: number[]): number | null {
  let w = engineers.length;
  while (w > 0 && busy[w - 1] < engineers[w - 1]) w--;
  return w === engineers.length ? null : w + 1;
}

export function tightest(r: Result) {
  const total = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
  return [...r.steps].sort((a, b) => total(b.waiting) - total(a.waiting))[0];
}
