import { bookTotals, ledger } from "./books";
import { FIRST_WEEK_OF_NEW_HELP, WEEKS, type Data, type Evaluation, type Item, type Option, type Placed, type Placement, type Settings, type Sorted } from "./engine";

export const money = (n: number) => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const num = (n: number) => (Math.round(n * 10) / 10).toLocaleString("en-US");
export const count = (n: number, one: string, more = `${one}s`) => `${num(n)} ${n === 1 ? one : more}`;
export const list = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);
export const week = (n: number | null) => (n === null ? "Not this quarter" : `Week ${n}`);
export const open = (items: Item[]) => items.filter((i) => i.state === "open");
export const holds = (item: Item, p: Placed) => p.land !== null && p.land <= item.due;
export const holding = (items: Item[], p: Placement) => open(items).filter((i) => holds(i, p[i.code]));

export function coverText(cover: Settings["cover"], weeks: number): string {
  if (cover === "avg") return "an average week";
  return cover === 0 ? `every one of the last ${weeks} weeks` : `${weeks - cover} of the last ${weeks} weeks`;
}

export function wayOut(o: Option): string {
  const extend = o.buys.filter((b) => b.who).map((b) => `extend the ${b.who} from week ${b.from} to week ${b.to}`);
  const add = o.buys.filter((b) => !b.who).map((b) => `bring in one more ${b.skill} contractor, ${b.hours} hours a week from week ${FIRST_WEEK_OF_NEW_HELP}`);
  const text = o.kind === "published" ? "keep the announced plan" : o.kind === "none" ? "spend nothing more and stop what does not fit" : list([...extend, ...add]);
  return text[0].toUpperCase() + text.slice(1);
}

/** Dates that hold in the replay, out of the dates an option would announce. */
export function kept(o: Option): { dates: number; hold: number; broken: string[] } {
  const promised = Object.keys(o.plan).filter((c) => o.plan[c].land !== null);
  const broken = promised.filter((c) => o.replay[c].land === null || o.replay[c].land! > o.plan[c].land!).sort();
  return { dates: promised.length, hold: promised.length - broken.length, broken };
}

export function reason(item: Item, p: Placed, forced: boolean): string {
  switch (p.why) {
    case "stopped": return "You stopped it.";
    case "waits": return `Waits for ${item.after}, which does not land this quarter.`;
    case "freeze": return "The work would end, but no go-live is allowed in the weeks that are left.";
    case "duration": return `Takes at least ${count(item.minWeeks, "week")}. Too few are left when it can start.`;
    case "hours": return `Needs ${num(p.need!)} ${p.skill} hours. Run work and the items ahead of it leave ${num(p.got!)}.`;
    case "not started": return "Not started.";
  }
  const late = p.land! - item.due;
  const text = late > 0 ? `${count(late, "week")} later than announced.` : late < 0 ? `${count(-late, "week")} earlier than announced.` : "As announced.";
  return forced && !item.must ? `${text} An item that must land waits for it.` : text;
}

/** Why an item the tool put late was not put first. */
export function trade(code: string, o: Option, alt: { land: number; loss: number; plan: Placement } | null): string {
  if (!alt || alt.loss <= 0) return "";
  const worse = Object.keys(o.plan).filter((c) => c !== code && o.plan[c].land !== null && (alt.plan[c]?.land ?? 99) > o.plan[c].land!);
  const gone = worse.filter((c) => !alt.plan[c]?.land);
  const later = worse.filter((c) => alt.plan[c]?.land);
  const parts = [...(gone.length ? [`${list(gone)} would drop out`] : []), ...(later.length ? [`${list(later)} would land later`] : [])];
  return `Going first, it could land in week ${alt.land}, but ${parts.join(" and ")}: ${money(alt.loss)} less in 12 months.`;
}

export interface Advice { ok: boolean; title: string; text: string; raise: number[] }

export function advice(e: Evaluation, set: Settings): Advice {
  const best = e.recommended;
  const limit = money(set.cap);
  const quote = (o: Option) => `"${wayOut(o)}" costs ${money(o.spend.total)}`;
  if (best) {
    const spend = best.spend.total;
    const without = e.options.find((o) => o.kind === "none")!;
    const parts = [spend ? `It costs ${money(spend)}, inside your limit of ${limit}.` : "It needs no extra money."];
    if (spend) parts.push(without.faults.length ? `Spending nothing is no way out: ${without.faults[0]}` : `After that cost it brings ${money(best.net - without.net)} more in 12 months than spending nothing.`);
    const top = e.best!;
    const more = top.overCap && top.net > best.net;
    if (more) parts.push(`Above your limit there is more: ${quote(top)} and brings ${money(top.net - best.net)} more in 12 months after its cost.`);
    const { broken } = kept(best);
    if (broken.length) parts.push(`In the replay ${list(broken)} would miss the new date. Set aside more run hours to get a safer date.`);
    return { ok: true, title: `Advice: ${wayOut(best)}.`, text: parts.join(" "), raise: more ? [top.spend.total] : [] };
  }
  const c = e.cheapest;
  if (c) {
    const parts = [`The cheapest one that works: ${quote(c)}.`];
    const top = e.best!;
    if (top.net > c.net) parts.push(`Clearly worth more: ${quote(top)} and brings ${money(top.net - c.net)} more in 12 months after its cost.`);
    return { ok: false, title: `No way out fits inside ${limit}.`, text: parts.join(" "), raise: [...new Set([c.spend.total, top.spend.total])] };
  }
  return {
    ok: false, title: "None of these ways out works.", raise: [],
    text: "Each one leaves a must-land item late or run work uncovered. Tell the executive team now: move the date, cut the work, or set aside fewer run hours and accept the risk.",
  };
}

export type Dates = Record<string, number | null>;
export const dates = (p: Placement): Dates => Object.fromEntries(Object.entries(p).map(([c, x]) => [c, x.land]));

export function differences(before: Dates, after: Dates): string[] {
  const out: string[] = [];
  for (const code of new Set([...Object.keys(before), ...Object.keys(after)])) {
    const a = before[code] ?? null;
    const b = after[code] ?? null;
    if (a === b) continue;
    out.push(a === null ? `${code} now lands in week ${b}.` : b === null ? `${code} drops out, it had week ${a}.` : `${code} moves from week ${a} to week ${b}.`);
  }
  return out;
}

export function movedHours(lines: Sorted[]): { toRun: number; toChange: number; chargedChange: number; total: number; runCharged: number; runTrue: number } {
  const h = (f: (l: Sorted) => boolean) => lines.filter(f).reduce((a, l) => a + l.hours, 0);
  return {
    toRun: h((l) => l.moved && l.book === "run"), toChange: h((l) => l.moved && l.book === "change"), chargedChange: h((l) => l.chargedBook === "change"),
    total: h(() => true), runCharged: h((l) => l.chargedBook === "run"), runTrue: h((l) => l.book === "run"),
  };
}

/** The ticket types behind the run hours charged to enhancements, the one with the most hours first. */
export function movedTypes(lines: Sorted[]): string {
  const hours = new Map<string, number>();
  for (const l of lines) if (l.moved && l.book === "run") hours.set(l.type, (hours.get(l.type) ?? 0) + l.hours);
  const types = [...hours].sort((a, b) => b[1] - a[1]).map(([t]) => t);
  return list(types.length > 5 ? [...types.slice(0, 5), "others"] : types);
}

/** What each book cost last quarter by the tickets, against its budget. */
function against(data: Data, set: Settings, lines: Sorted[]): string {
  const [run, change] = bookTotals(ledger(data, lines), set);
  const gap = (t: { gap: number; budget: number }, whose: string) => (Math.round(t.gap) === 0 ? `the same as ${whose} budget` : `${money(Math.abs(t.gap))} ${t.gap > 0 ? "over" : "under"} ${whose} budget of ${money(t.budget)}`);
  return `Run cost ${money(run.sorted)} last quarter by its tickets, ${gap(run, "its")}. Enhancements cost ${money(change.sorted)}, ${gap(change, "their")}.`;
}

export function note(data: Data, set: Settings, e: Evaluation, o: Option): string {
  const m = movedHours(e.sorted);
  const pct = (n: number) => (m.total ? Math.round((100 * n) / m.total) : 0);
  const all = open(data.items);
  const landing = o.order.map((c) => all.find((i) => i.code === c)!).filter((i) => o.plan[i.code].land !== null).sort((a, b) => o.plan[a.code].land! - o.plan[b.code].land!);
  const out = all.filter((i) => o.plan[i.code].land === null);
  const k = kept(o);
  const weeks = Object.values(e.actual)[0].length;
  const risks = [
    ...o.faults,
    ...(o.idle > 0.5 ? [`${num(o.idle)} of the bought hours have no work in the plan yet.`] : []),
    ...(o.overCap ? [`The extra money is ${money(o.spend.total - set.cap)} above the limit of ${money(set.cap)}.`] : []),
    ...(k.broken.length ? [`In a replay of last quarter ${list(k.broken)} would miss the new date.`] : [`In a replay of last quarter all ${k.dates} new dates hold.`]),
    "The replay knows only last quarter. A worse one would move dates.",
  ];
  const lines = [
    "DECISION", `${wayOut(o)}.`, "",
    "WHY",
    `Running the platform took ${pct(m.runTrue)}% of the team's hours last quarter. ${pct(m.runCharged) === pct(m.runTrue) ? "The books said the same." : `The books said ${pct(m.runCharged)}%.`}${m.toRun > 0 ? ` ${num(m.toRun)} hours of run work were charged to enhancements.` : ""}`,
    `From now on run hours are set aside first, enough for ${coverText(set.cover, weeks)}: ${list(Object.entries(e.reserve).map(([s, h]) => `${num(h)} a week for ${s}`))}.`, "",
    "MONEY",
    against(data, set, e.sorted),
    o.spend.total ? `${money(o.spend.total)} more this quarter: ${money(o.spend.run)} for run work and ${money(o.spend.change)} for enhancements.` : "No extra money this quarter.", "",
    "DATES TO PROMISE",
    ...landing.map((i) => `${i.code} ${i.name}: week ${o.plan[i.code].land}${o.plan[i.code].land === i.due ? "" : ` (announced: week ${i.due})`}${e.musts.has(i.code) ? ", must land" : ""}`),
    ...(landing.length ? [] : ["None."]), "",
    "NOT THIS QUARTER",
    ...out.map((i) => `${i.code} ${i.name}: ${reason(i, o.plan[i.code], e.musts.has(i.code))}`),
    ...(out.length ? [] : ["Nothing is left out."]), "",
    "WHAT CAN STILL GO WRONG", ...risks,
  ];
  return lines.join("\n");
}

export function freezeWeeks(text: string): number[] | null {
  const parts = text.split(/[\s,;]+/).filter(Boolean);
  const weeks = parts.map(Number);
  return weeks.every((w) => Number.isInteger(w) && w >= 1 && w <= WEEKS) ? [...new Set(weeks)].sort((a, b) => a - b) : null;
}
