import { num, usd } from "./forecast";
import type { Entry, Plan, YesCost } from "./plan";
import type { Desk } from "./types";

const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

/** One sentence on why an entry stands where it stands. */
export function why(e: Entry, p: Plan, cost: YesCost | undefined, d: Desk): string {
  const [m] = e.members, f = m.forecast;
  const title = (id: string) => `"${p.entries.find((x) => x.id === id)?.title ?? id}"`;
  const brand = f.brandedShare > 0.5 ? `${(Math.floor(f.brandedShare * 1000) / 10).toFixed(1)}% of these clicks are people who typed the brand name, they come anyway. ` : "";
  if (e.status === "held") return `${m.claims!.say}: ${m.claims!.found.join(", ")}`;
  if (e.status === "none") return f.warnings[0] ?? (f.lines[0] ? `${brand}Nothing to gain. "${f.lines[0].query}": ${f.lines[0].note}` : `${brand}No search data that supports it`);
  if (e.status === "wait") {
    if (!cost?.fits) return `${brand}Does not fit: it needs more days than a team has free`;
    return `${brand}Saying yes costs ${usd(cost.lost)}${cost.out.length ? ` and pushes out ${list(cost.out.map(title))}` : ""}${cost.into.length ? `. ${list(cost.into.map(title))} would then fit` : ""}`;
  }
  const forced = e.pinned ? `Your call. ${cost && cost.lost >= 0.5 ? `It costs ${usd(cost.lost)}. ` : "It costs nothing. "}` : "";
  if (e.members.length > 1) return `${forced}Too small to do one by one. Together they save ${(e.members.length - 1) * 0.5} days of handling`;
  if (m.request.kind === "speed") return `${forced}No extra visits, more orders from ${num(f.clicks - f.brandedClicks)} visits a month at a ${d.settings.speedLift}% lift`;
  const top = f.lines[0];
  if (!top || top.gain <= 0) return `${forced}${brand}No measurable gain`;
  return `${forced}${brand}Biggest search "${top.query}": ${top.from && top.to && top.to !== top.from ? `position ${top.from.toFixed(1)} to about ${top.to.toFixed(1)}` : top.note.replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())}`;
}

/** What an action did to the list, in words. */
export function changes(before: Plan, after: Plan): string[] {
  const flat = (p: Plan) => new Map(p.entries.flatMap((e) => e.members.map((m) => [m.request.id, { e, name: m.request.title }] as const)));
  const a = flat(before), b = flat(after), out: string[] = [];
  const names = (f: (id: string) => boolean) => [...b].filter(([id]) => f(id)).map(([, v]) => `"${v.name}"`);
  const now = (m: typeof a, id: string) => m.get(id)?.e.status === "now";
  const fresh = [...b].filter(([id]) => !a.has(id));
  for (const [, v] of fresh) out.push(`"${v.name}" enters at number ${v.e.rank} of ${after.entries.length}${v.e.status === "now" ? ", in this month" : ""}`);
  const into = names((id) => a.has(id) && now(b, id) && !now(a, id)), gone = names((id) => a.has(id) && now(a, id) && !now(b, id));
  if (into.length) out.push(`Into the month: ${list(into)}`);
  if (gone.length) out.push(`Out of the month: ${list(gone)}`);
  if (Math.abs(after.value - before.value) >= 1) out.push(`The month is worth ${usd(after.value)}, it was ${usd(before.value)}`);
  const moved = [...b].filter(([id, v]) => a.has(id) && a.get(id)!.e.rank !== v.e.rank).length;
  if (!into.length && !gone.length) out.push(moved && !fresh.length ? `${moved} requests changed place, the month's work stays the same` : "The month's work stays the same");
  return out;
}
