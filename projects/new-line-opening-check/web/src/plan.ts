import { START, type List, type Site, type Way } from "./site";

export type Opening = { person: string; thing: string; route: Way[] };
export type Wish = { day: number; minutes: number; weeks: number; must: number[]; out: number[] };
export type Plan =
  | { ok: true; keep: number[]; stopgaps: number[]; until: number; stopgapWeeks: number; cost: number; minutes: number; exact: boolean }
  | { ok: false; earliest: number | null; leastMinutes: number | null; left: Opening | null; exact: boolean; sure: boolean };

/** A way as one person can use it: places as numbers, the fixes that close it as bits. */
type Step = { way: number; from: number; to: number; needs: number[]; shut: number };
type Table = { place: Map<string, number>; places: string[]; steps: Step[][]; work: number[][]; barred: number[][] };
const tables = new WeakMap<Site, Table>();
function tableOf(site: Site): Table {
  let t = tables.get(site);
  if (!t) {
    const places = [...new Set([START, ...site.ways.flatMap((w) => [w.from, w.to, ...w.needs])])], place = new Map(places.map((n, i) => [n, i])), at = (n: string) => place.get(n) ?? -1;
    t = {
      places, place,
      steps: site.people.map((p) => site.ways.flatMap((w, way) => (w.who.includes(p.name)
        ? [{ way, from: at(w.from), to: at(w.to), needs: w.needs.map(at), shut: site.fixes.reduce((m, f, i) => (f.closes.includes(w.id) && !f.keeps.includes(p.name) ? m | (1 << i) : m), 0) }] : []))),
      work: site.people.map((p) => p.work.map(at)), barred: site.people.map((p) => site.things.filter((x) => !p.cleared.includes(x)).map(at)),
    };
    tables.set(site, t);
  }
  return t;
}
const bits = (set: number[]) => set.reduce((m, i) => m | (1 << i), 0);

type Reach = { round: Int16Array; by: Int16Array };
/** Everything one person can get to: in which round, and by which way. Rounds keep the routes short. */
function reach(site: Site, person: number, closed: number, only?: List): Reach {
  const t = tableOf(site), round = new Int16Array(t.places.length).fill(-1), by = new Int16Array(t.places.length).fill(-1);
  round[0] = 0;
  let open = t.steps[person].filter((s) => !(s.shut & closed) && (!only || site.ways[s.way].list === only));
  for (let r = 1; ; r++) {
    const before = open.length;
    open = open.filter((s) => {
      if (round[s.to] >= 0) return false;
      const had = (n: number) => round[n] >= 0 && round[n] < r;
      if (!had(s.from) || !s.needs.every(had)) return true;
      round[s.to] = r; by[s.to] = s.way;
      return false;
    });
    if (open.length === before) return { round, by };
  }
}

function routeTo(site: Site, got: Reach, thing: number): number[] {
  const { place } = tableOf(site), used = new Set<number>(), open = [thing], round = (w: number) => got.round[place.get(site.ways[w].to)!];
  while (open.length) {
    const w = got.by[open.pop()!];
    if (w < 0 || used.has(w)) continue;
    used.add(w);
    open.push(...[site.ways[w].from, ...site.ways[w].needs].map((n) => place.get(n)!));
  }
  return [...used].sort((a, b) => round(a) - round(b) || a - b);
}

/** Each person and thing where the person is not cleared and still gets there. */
export function openings(site: Site, fixes: number[], only?: List): Opening[] {
  return site.people.flatMap((p, i) => {
    const got = reach(site, i, bits(fixes), only);
    return tableOf(site).barred[i].filter((t) => got.round[t] >= 0).map((t) => ({ person: p.name, thing: tableOf(site).places[t], route: routeTo(site, got, t).map((w) => site.ways[w]) }));
  });
}

/** Work that no longer goes on: a place somebody needs for the job and cannot reach any more. */
export function stopped(site: Site, fixes: number[]): { person: string; place: string }[] {
  return site.people.flatMap((p, i) => { const got = reach(site, i, bits(fixes)); return p.work.filter((_, k) => got.round[tableOf(site).work[i][k]] < 0).map((place) => ({ person: p.name, place })); });
}

/** Person-minutes a set of fixes takes out of each shift. */
export function changes(site: Site, fixes: number[]): { minutes: number } {
  return { minutes: fixes.reduce((n, i) => n + minutesOf(site, i), 0) };
}
export const minutesOf = (site: Site, i: number) => (site.fixes[i].seconds * site.ways.filter((w) => site.fixes[i].closes.includes(w.id)).reduce((n, w) => n + w.uses, 0)) / 60;

/** Weeks a fix that comes after the opening is waited for. */
const wait = (site: Site, w: Wish, i: number) => Math.max(0, Math.ceil((site.fixes[i].days - w.day) / 7));
/** What a lasting fix costs: once, and by the week from the day it is in place. */
export const costOf = (site: Site, w: Wish, i: number) => site.fixes[i].once + site.fixes[i].weekly * Math.max(0, w.weeks - wait(site, w, i));

type Found = { set: number[]; value: number };
/** How many sets are looked at before the search stops: for the plan itself, and for each side question. */
const STEPS = 8000, ASIDE = 1000;

/**
 * Cheapest set that closes each opening. It takes one open route and tries each fix that breaks it; a fix tried before is
 * then left out, so each set is seen once. Closing more can only cost more and stop more work, which is what cuts a branch off.
 */
function search(site: Site, start: number[], allowed: number[], limit: number, value: (set: number[]) => number, count: { left: number }, roof = Infinity, found?: (set: number[]) => number): Found | null {
  const { steps, work, barred } = tableOf(site), minutes = site.fixes.map((_, i) => minutesOf(site, i)), broken = stopped(site, []).length;
  let top: Found | null = null, bar = roof;
  const go = (set: number[], may: number[]) => {
    if (count.left-- <= 0 || value(set) >= bar) return;
    if (set.reduce((n, i) => n + minutes[i], 0) > limit + 1e-9) return;
    const closed = bits(set);
    let route: number[] | null = null, who = 0, lost = 0;
    for (let p = 0; p < site.people.length; p++) {
      const got = reach(site, p, closed);
      for (const w of work[p]) if (got.round[w] < 0) lost++;
      const thing = route ? undefined : barred[p].find((t) => got.round[t] >= 0);
      if (thing !== undefined) { route = routeTo(site, got, thing); who = p; }
    }
    if (lost > broken) return;
    if (!route) {
      const v = found ? found(set) : value(set);
      if (v < bar) { bar = v; top = { set: [...set].sort((a, b) => a - b), value: v }; }
      return;
    }
    const used = route, breaks = steps[who].reduce((m, s) => (used.includes(s.way) ? m | s.shut : m), 0);
    const tries = may.filter((i) => breaks & (1 << i)).sort((a, b) => value([a]) - value([b]) || minutes[a] - minutes[b]);
    tries.forEach((f, k) => { const gone = new Set(tries.slice(0, k + 1)); go([...set, f], may.filter((i) => !gone.has(i))); });
  };
  go(start, allowed.filter((i) => !start.includes(i)));
  return top;
}

const memo = new WeakMap<Site, Map<string, Plan>>();

/** The lasting fixes and the stopgaps until they are in place, cheapest together over the weeks asked for. */
export function best(site: Site, w: Wish, explain = true, steps = STEPS): Plan {
  const kept = memo.get(site) ?? new Map<string, Plan>(), key = JSON.stringify([w.day, w.minutes, w.weeks, [...w.must].sort(), [...w.out].sort(), explain, steps]);
  memo.set(site, kept);
  if (!kept.has(key)) { if (kept.size > 400) kept.clear(); kept.set(key, work(site, w, explain, steps)); }
  return kept.get(key)!;
}

function work(site: Site, w: Wish, explain: boolean, steps: number): Plan {
  const all = site.fixes.map((_, i) => i).filter((i) => !w.out.includes(i)), must = w.must.filter((i) => !w.out.includes(i)), count = { left: steps };
  const total = (set: number[], weeks?: number) => set.reduce((n, i) => n + (weeks === undefined ? costOf(site, w, i) : site.fixes[i].once + site.fixes[i].weekly * weeks), 0);
  // Of two plans with the same bill, the one with less line time wins, then the one with fewer fixes.
  const ranked = (set: number[], weeks?: number) => total(set, weeks) + changes(site, set).minutes * 1e-4 + set.length * 1e-6;
  const lasting = (set: number[]) => ranked(set), ready = all.filter((i) => site.fixes[i].days <= w.day);
  const gap = (set: number[], roof = Infinity) => {
    const late = set.filter((i) => site.fixes[i].days > w.day);
    if (!late.length) return { stop: [] as number[], weeks: 0, until: 0, cost: 0 };
    const until = Math.max(...late.map((i) => site.fixes[i].days)), weeks = Math.min(w.weeks, Math.ceil((until - w.day) / 7)), here = set.filter((i) => !late.includes(i));
    const f = search(site, here, ready.filter((i) => !set.includes(i)), w.minutes, (s) => ranked(s.filter((i) => !here.includes(i)), weeks), count, roof);
    return f && { stop: f.set.filter((i) => !here.includes(i)), weeks, until, cost: f.value };
  };
  let least = Infinity, bridge: ReturnType<typeof gap> = null;
  const top = search(site, must, all, w.minutes, lasting, count, Infinity, (set) => {
    const g = gap(set, least - lasting(set)), v = g ? lasting(set) + g.cost : Infinity;
    if (v < least) { least = v; bridge = g; }
    return v;
  });
  if (top && bridge) {
    const g: NonNullable<ReturnType<typeof gap>> = bridge;
    return { ok: true, keep: top.set, stopgaps: g.stop, until: g.until, stopgapWeeks: g.weeks, cost: total(top.set) + total(g.stop, g.weeks), minutes: Math.max(changes(site, top.set).minutes, changes(site, [...top.set.filter((i) => site.fixes[i].days <= w.day), ...g.stop]).minutes), exact: count.left > 0 };
  }
  const exact = count.left > 0;
  if (!explain) return { ok: false, earliest: null, leastMinutes: null, left: null, exact, sure: exact };
  const later = [...new Set(all.map((i) => site.fixes[i].days))].filter((d) => d > w.day).sort((a, b) => a - b);
  const tried = { left: STEPS };
  const quick = search(site, must.filter((i) => ready.includes(i)), ready, Infinity, (s) => changes(site, s).minutes, tried);
  // What stays open when every fix that is ready in time is used, as long as nobody's work stops.
  const before = stopped(site, []).length, harmless = ready.reduce<number[]>((set, i) => (stopped(site, [...set, i]).length > before ? set : [...set, i]), []);
  let earliest: number | null = null, sure = exact;
  for (const day of later) {
    const p = best(site, { ...w, day }, false, ASIDE);
    if (p.ok) { earliest = day; break; }
    if (!p.exact) sure = false;
  }
  return { ok: false, exact, sure, earliest, leastMinutes: quick && tried.left > 0 && quick.value > w.minutes ? quick.value : null, left: openings(site, harmless)[0] ?? null };
}

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const tidy = (n: number) => (Math.round(n * 10) / 10).toLocaleString("en-US");

/** Why a fix is not in the plan: tried for real, by forcing it in. */
export function whyNot(site: Site, w: Wish, plan: Plan, fix: number): string {
  if (w.out.includes(fix)) return "You ruled it out.";
  const alone = stopped(site, [fix])[0];
  if (alone && !stopped(site, []).length) return `It stops work: ${alone.person} could no longer reach ${alone.place}.`;
  if (!plan.ok) {
    if (site.fixes[fix].days > w.day) return `Too late: in place on day ${site.fixes[fix].days} at the earliest.`;
    if (minutesOf(site, fix) > w.minutes) return `It takes ${tidy(minutesOf(site, fix))} minutes a shift. You allow ${tidy(w.minutes)}.`;
    if (!plan.exact) return "Not tried: this site is too large to try every plan.";
    return plan.leastMinutes !== null ? `Ready in time, but a complete plan takes at least ${tidy(plan.leastMinutes)} minutes a shift.` : "Ready in time, but the fixes that are ready in time do not close everything within your limits.";
  }
  if (!plan.exact) return "Not tried: this site is too large to try every plan.";
  const forced = best(site, { ...w, must: [...w.must, fix] }, false, ASIDE);
  if (!forced.exact) return "Not tried: this site is too large to try every plan.";
  if (!forced.ok) {
    if (minutesOf(site, fix) > w.minutes) return `It alone takes ${tidy(minutesOf(site, fix))} minutes a shift, more than the line can give.`;
    const steps = { left: ASIDE }, may = site.fixes.map((_, i) => i).filter((i) => !w.out.includes(i));
    const quick = search(site, [...new Set([...w.must, fix])], may, Infinity, (s) => changes(site, s).minutes, steps);
    return quick && steps.left > 0 && quick.value > w.minutes ? `A complete plan with it takes at least ${tidy(quick.value)} minutes a shift. You allow ${tidy(w.minutes)}.` : "No plan with it can be ready by that day.";
  }
  const extra = forced.cost - plan.cost, dropped = plan.keep.filter((i) => !forced.keep.includes(i));
  const same = `at the same price, with ${tidy(forced.minutes)} instead of ${tidy(plan.minutes)} minutes a shift`;
  return dropped.length ? `It would replace ${dropped.map((i) => site.fixes[i].name).join(" and ")}, ${extra ? `for ${money(extra)} more` : same}.`
    : `Not needed for these routes. It would add ${money(extra)} and close nothing that is still open.`;
}

/** The day asked for and the days on which the answer changes. */
export function dates(site: Site, w: Wish): { day: number; plan: Plan }[] {
  const days = [...new Set([w.day, ...site.fixes.map((f) => f.days)])].sort((a, b) => a - b), out: { day: number; plan: Plan }[] = [];
  let last = "";
  if (!best(site, w).exact) return [{ day: w.day, plan: best(site, w) }];
  for (const day of days) {
    const plan = day === w.day ? best(site, w) : best(site, { ...w, day }, false, ASIDE), mark = plan.ok ? JSON.stringify([plan.keep, plan.stopgaps, plan.cost]) : "";
    if (day === w.day || (plan.ok && plan.exact && mark !== last)) out.push({ day, plan });
    if (plan.ok) last = mark;
  }
  return out;
}
