import { customersOf, outcome, ticketItems, type Model, type Route } from "./graph";
import type { Ticket, World } from "./parse";

export type Hours = Record<string, number>;
export type Pin = "must" | "hold";
export type Pins = Record<string, Pin>;
export interface Exposure { customers: number; stores: string[]; routes: Route[] }
export interface Planned extends Ticket { chosen: boolean; pin?: Pin; group: "do" | "exception" | "wait"; late: boolean; reason: string }
export interface Plan {
  monday: string; friday: string;
  tickets: Planned[]; chosen: Planned[]; exceptions: Planned[];
  before: Exposure; after: Exposure;
  used: Hours; hours: Hours;
  /** False when there are too many tickets on routes to try every choice. */
  exact: boolean;
  problem: string | null;
}
export interface MoreHours { team: string; extra: number; customers: number; exceptions: number }

/** Above this many tickets on routes the search of every choice gives way to a step-by-step choice. */
export const EXACT_LIMIT = 14;
const EPS = 1e-9;

export const addDays = (day: string, n: number) => new Date(Date.parse(`${day}T00:00:00Z`) + n * 864e5).toISOString().slice(0, 10);
const DAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
export const showDay = (day: string) => DAY.format(new Date(`${day.slice(0, 10)}T00:00:00Z`)).replace(",", "");
export const many = (n: number, one: string, more = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : more}`;
export const names = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);

const known = new WeakMap<Model, Map<string, Exposure>>();
export function exposure(m: Model, done: Iterable<string>): Exposure {
  const set = new Set([...done].filter((x) => m.relevant.has(x)));
  const key = [...set].sort().join("|");
  const cache = known.get(m) ?? new Map<string, Exposure>();
  known.set(m, cache);
  let e = cache.get(key);
  if (!e) {
    const o = outcome(m, set);
    cache.set(key, (e = { ...o, customers: customersOf(m, o.stores) }));
  }
  return e;
}

const sum = (ts: Ticket[]) => ts.reduce<Hours>((a, t) => ({ ...a, [t.team]: (a[t.team] ?? 0) + t.hours }), {});
const fits = (use: Hours, hours: Hours) => Object.entries(use).every(([team, h]) => h <= (hours[team] ?? 0) + EPS);

/** Every choice of `from` that fits beside `base`. Exponential, so only for short lists. */
function* choices(from: Ticket[], base: Ticket[], limit: (use: Hours) => boolean): Generator<Ticket[]> {
  const use = sum(base);
  const picked: Ticket[] = [];
  function* go(i: number): Generator<Ticket[]> {
    if (i === from.length) { yield [...base, ...picked]; return; }
    const t = from[i];
    use[t.team] = (use[t.team] ?? 0) + t.hours;
    if (limit(use)) { picked.push(t); yield* go(i + 1); picked.pop(); }
    use[t.team] -= t.hours;
    yield* go(i + 1);
  }
  yield* go(0);
}

const key = (m: Model, ts: Ticket[], friday: string, open: Ticket[]): number[] => {
  const e = exposure(m, ts.map((t) => t.id));
  return [e.customers, e.routes.length, open.filter((t) => t.due <= friday && !ts.includes(t)).length, ts.reduce((a, t) => a + t.hours, 0)];
};
const less = (a: number[], b: number[] | null) => {
  if (!b) return true;
  const i = a.findIndex((x, j) => Math.abs(x - b[j]) > EPS);
  return i >= 0 && a[i] < b[i];
};

/** Tickets on routes, without those a ticket of the same team covers in full for no more hours and no later concern. */
function worthTrying(m: Model, free: Ticket[], friday: string): Ticket[] {
  const on = free.filter((t) => m.relevant.has(t.id));
  const items = new Map(on.map((t) => [t, ticketItems(t)]));
  const beats = (u: Ticket, t: Ticket) => u.team === t.team && u.hours <= t.hours && (u.due <= friday || t.due > friday) && items.get(t)!.every((i) => items.get(u)!.includes(i));
  return on.filter((t, i) => !on.some((u, j) => u !== t && beats(u, t) && (!beats(t, u) || j < i)));
}

/** Most due tickets for the hours left: with equal worth, the shortest first is the best choice. */
function fill(ts: Ticket[], rest: Ticket[], hours: Hours, friday: string): Ticket[] {
  const out = [...ts];
  for (const t of rest.filter((x) => x.due <= friday && !ts.includes(x)).sort((a, b) => a.hours - b.hours || (a.due < b.due ? -1 : 1))) {
    if (fits(sum([...out, t]), hours)) out.push(t);
  }
  return out;
}

function stepwise(m: Model, from: Ticket[], base: Ticket[], hours: Hours): Ticket[] {
  let now = [...base];
  const worth = (ts: Ticket[]) => { const e = exposure(m, ts.map((t) => t.id)); return [e.customers, e.routes.length]; };
  for (;;) {
    const left = from.filter((t) => !now.includes(t));
    const tries = left.map((t) => [...now, t]);
    if (left.length <= 40) left.forEach((a, i) => left.slice(i + 1).forEach((b) => tries.push([...now, a, b])));
    let best: number[] = worth(now), pick: Ticket[] | null = null;
    for (const t of tries) if (fits(sum(t), hours) && less(worth(t), best)) { best = worth(t); pick = t; }
    if (!pick) break;
    now = pick;
  }
  for (const t of [...now]) {
    const without = now.filter((x) => x !== t);
    if (!base.includes(t) && !less(worth(now), worth(without))) now = without;
  }
  return now;
}

export function makePlan(w: World, m: Model, hours: Hours, pins: Pins, monday: string): Plan {
  const friday = addDays(monday, 4);
  const open = m.tickets;
  const must = open.filter((t) => pins[t.id] === "must");
  const free = open.filter((t) => !pins[t.id]);
  const onRoute = worthTrying(m, free, friday);
  const rest = free.filter((t) => !onRoute.includes(t));
  const exact = onRoute.length <= EXACT_LIMIT;
  const over = Object.entries(sum(must)).filter(([team, h]) => h > (hours[team] ?? 0) + EPS);
  let picked = must;
  if (!over.length) {
    if (exact) {
      let best: number[] | null = null;
      for (const c of choices(onRoute, must, (use) => fits(use, hours))) {
        const e = exposure(m, c.map((t) => t.id));
        if (best && (e.customers > best[0] || (e.customers === best[0] && e.routes.length > best[1]))) continue;
        const full = fill(c, rest, hours, friday);
        const k = key(m, full, friday, open);
        if (less(k, best)) { best = k; picked = full; }
      }
    } else picked = fill(stepwise(m, onRoute, must, hours), free, hours, friday);
  }

  const ids = picked.map((t) => t.id);
  const before = exposure(m, []), after = exposure(m, ids);
  const tickets = open.map((t): Planned => {
    const chosen = picked.includes(t);
    return {
      ...t, chosen, pin: pins[t.id], late: t.due < monday,
      group: chosen ? "do" : t.due <= friday ? "exception" : "wait",
      reason: reason(w, m, t, chosen, pins[t.id], picked, after),
    };
  });
  return {
    monday, friday, tickets, chosen: tickets.filter((t) => t.chosen), exceptions: tickets.filter((t) => t.group === "exception"),
    before, after, used: sum(picked), hours, exact,
    problem: over.length ? over.map(([team, h]) => `The must-do tickets need ${h} ${team} hours and there are ${hours[team] ?? 0}. Release one or find the hours.`).join(" ") : null,
  };
}

function reason(w: World, m: Model, t: Ticket, chosen: boolean, pin: Pin | undefined, picked: Ticket[], after: Exposure): string {
  const ids = picked.map((x) => x.id);
  const without = exposure(m, ids.filter((x) => x !== t.id));
  if (chosen) {
    const asked = pin === "must" ? "You marked it must do. " : "";
    if (without.customers > after.customers) return `${asked}Without it ${many(without.customers, "customer")} could be reached instead of ${after.customers}.`;
    if (without.routes.length > after.routes.length) return `${asked}It closes ${many(without.routes.length - after.routes.length, "more route")}. The same customers can still be reached another way.`;
    return asked ? `${asked}No open route needs it this week.` : `No open route needs it this week. It is due ${showDay(t.due)} and it fits in the hours left.`;
  }
  const held = pin === "hold" ? "You put it off. " : "";
  const items = ticketItems(t);
  if (!m.relevant.has(t.id)) {
    const met = m.steps.some((s) => s.needs.some((g) => g.some((i) => items.includes(i))));
    if (met) return held + (t.kind === "require-mfa" ? "This account can be taken over, but it opens no customer data."
      : "Today an outsider can get this far, but nothing behind it holds customer data.");
    if (t.kind === "patch") {
      const f = w.findings.filter((x) => t.targets.includes(x.id));
      if (!f.length) return `${held}Its finding is not in the scan, so it cannot be judged.`;
      if (f.every((x) => !x.control || x.port === null)) return `${held}Only someone already on the machine can use this flaw. It opens no new route.`;
      return `${held}No outsider can get to this flaw: no rule lets them in on port ${[...new Set(f.map((x) => x.port))].join(", ")}.`;
    }
    return `${held}No route found in the files uses this.`;
  }
  const withIt = exposure(m, [...ids, t.id]);
  if (withIt.customers < after.customers || withIt.routes.length < after.routes.length) {
    const gain = withIt.customers < after.customers ? `It would bring the number from ${after.customers} to ${withIt.customers}` : "It would close another route";
    if (held) return `${held}${gain}.`;
    const beside = picked.filter((x) => x.team === t.team).map((x) => x.id);
    return `${gain}, but it needs ${t.hours} ${t.team} hours and does not fit${beside.length ? ` beside ${names(beside)}` : ""}.`;
  }
  const same = picked.filter((c) => {
    const gone = ids.filter((x) => x !== c.id);
    return exposure(m, [...gone, t.id]).routes.length < exposure(m, gone).routes.length;
  }).map((c) => c.id);
  return `${held}${same.length ? `Its route is already cut by ${names(same)}.` : "On its own it closes no route: another way stays open beside it."}`;
}

/** The comparison: the same hours spent down a list sorted by score or by due date. */
export function greedy(_w: World, m: Model, hours: Hours, by: "score" | "due"): Exposure & { tickets: string[] } {
  const sorted = [...m.tickets].sort((a, b) => (by === "score" ? b.score - a.score : a.due < b.due ? -1 : a.due > b.due ? 1 : 0));
  const out: Ticket[] = [];
  for (const t of sorted) if (fits(sum([...out, t]), hours)) out.push(t);
  return { ...exposure(m, out.map((t) => t.id)), tickets: out.map((t) => t.id) };
}

export const teamsOf = (w: World) => [...new Set(w.tickets.map((t) => t.team))].sort();

/** For each team alone: the fewest extra hours that bring the number of customers down. */
export function moreHours(w: World, m: Model, hours: Hours, pins: Pins, monday: string, now = makePlan(w, m, hours, pins, monday)): MoreHours[] {
  if (now.problem || !now.exact || now.after.customers === 0) return [];
  const must = m.tickets.filter((t) => pins[t.id] === "must");
  const onRoute = worthTrying(m, m.tickets.filter((t) => !pins[t.id]), now.friday);
  return teamsOf(w).flatMap((team) => {
    const most = { ...hours, [team]: (hours[team] ?? 0) + 40 };
    let extra = Infinity;
    for (const c of choices(onRoute, must, (use) => fits(use, most))) {
      const need = Math.ceil((sum(c)[team] ?? 0) - (hours[team] ?? 0) - EPS);
      if (need > 0 && need < extra && exposure(m, c.map((t) => t.id)).customers < now.after.customers) extra = need;
    }
    if (extra === Infinity) return [];
    const p = makePlan(w, m, { ...hours, [team]: (hours[team] ?? 0) + extra }, pins, monday);
    return [{ team, extra, customers: p.after.customers, exceptions: p.exceptions.length }];
  });
}
