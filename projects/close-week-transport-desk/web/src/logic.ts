import type { Calendar, Desk, Problem, Review, Row, Transport } from "./types";

export const money = (n: number) => "$" + n.toLocaleString("en-US");
export const day = (iso: string) => {
  const d = new Date(iso.slice(0, 10) + "T00:00:00Z");
  const part = (o: Intl.DateTimeFormatOptions) => d.toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });
  return `${part({ weekday: "short" })} ${d.getUTCDate()} ${part({ month: "short" }).slice(0, 3)}`;
};
export const nightOf = (c: Calendar, window: number) => (window === 3 ? "after the close" : day(window === 1 ? c.first : c.second));

export function costText(t: Transport, row: Row, c: Calendar): string {
  const until = { 1: c.first, 2: c.second, 3: c.reopen }[row.window];
  const days = (Date.parse(until) - Date.parse(c.first)) / 86_400_000;
  const parts = [];
  if (row.window === 3 && t.miss_cost) parts.push(`${money(t.miss_cost)} for missing the close`);
  if (t.day_cost && days) parts.push(`${money(t.day_cost)} a day for ${days} day${days === 1 ? "" : "s"}`);
  return parts.length > 1 ? `${money(row.cost)}: ${parts.join(" and ")}` : parts[0] ?? money(row.cost);
}

export function changes(before: Review, after: Review, desk: Desk): string[] {
  const old = new Map(before.transports.map((t) => [t.id, t]));
  const title = new Map(desk.queue.map((t) => [t.id, t.title]));
  const out = after.transports.flatMap((t) => {
    const was = old.get(t.id);
    if (!was || was.window === t.window) return [];
    return [`${title.get(t.id)} moves from ${nightOf(desk.calendar, was.window)} to ${nightOf(desk.calendar, t.window)}. ${t.why}`];
  });
  const diff = after.cost - before.cost;
  if (diff) out.push(`Cost of waiting: ${money(before.cost)} → ${money(after.cost)}.`);
  return out;
}

/** One sentence for one thing an import would break. */
export function harm(p: Problem, title: (id: string) => string): string {
  if (p.kind === "carried") return `${p.object} also holds ${p.change} (${title(p.change)}). That change is not in the plan, and it would go live too.`;
  if (p.kind === "undone") return `${p.object} would lose ${p.change} (${title(p.change)}). That change is live today or goes in first, and this version is older.`;
  if (p.kind === "missing") return `${p.object} would not exist in production. It comes with ${p.change}. The program would stop with a short dump.`;
  return `${p.object} would be an older version than the one this was tested with. The newer one comes with ${p.change}.`;
}
