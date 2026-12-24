export const WEEKS = 13;
/** Two weeks to find and brief somebody new. */
export const FIRST_WEEK_OF_NEW_HELP = 3;
export const NEW_HELP_HOURS = [8, 16, 24, 32];
/** Values are estimates, so a dearer way out must beat a cheaper one by this share to be advised. */
export const CLEARLY = 0.05;
const YEAR = 52;
const FULL_SEARCH = 7;
/** Orders the swap search may try for all ways out together, so that 40 items do not hold up the page. */
const TRIES = 8000;
const EPS = 1e-6;

export type Book = "run" | "change";
export type Rule = Book | "warranty";
export type Choice = "keep" | "stop";
export interface Person { name: string; skill: string; hours: number; kind: "employee" | "contractor"; rate: number; until: number }
export interface Item {
  code: string; name: string; state: "open" | "shipped"; live: number | null; must: boolean; due: number;
  value: number; minWeeks: number; after: string | null; needs: Record<string, number>;
}
export interface LogLine { week: number; person: string; charged: string; ticket: string; type: string; about: string; hours: number }
export interface Data { people: Person[]; items: Item[]; log: LogLine[] }
export interface Settings {
  /** "avg", or how many weeks of the history may need more hours than are set aside. */
  cover: "avg" | number;
  warranty: number; cap: number; freeze: number[]; rate: number; runBudget: number; changeBudget: number;
  choice: Record<string, Choice>; rules: Record<string, Rule>;
}
export interface Sorted extends LogLine { book: Book; chargedBook: Book; to: string; moved: boolean; unsorted: boolean; reason: string }
export type Grid = Record<string, number[]>;
export interface Purchase { skill: string; hours: number; from: number; to: number; rate: number; who?: string }
export interface Placed {
  land: number | null; start: number | null;
  why: "" | "hours" | "freeze" | "waits" | "duration" | "stopped" | "not started";
  skill?: string; need?: number; got?: number; used: Grid;
}
export type Placement = Record<string, Placed>;
export interface Option {
  id: string; kind: "published" | "none" | "extend" | "add" | "both"; buys: Purchase[]; spend: { total: number; run: number; change: number };
  order: string[]; loose: string[]; plan: Placement; replay: Placement; free: Grid; replayFree: Grid; cap: Grid; uncovered: { skill: string; week: number; hours: number }[];
  backlog: Grid; faults: string[]; idle: number; overCap: boolean; value: number; net: number; ok: boolean;
}
export interface Evaluation {
  sorted: Sorted[]; charged: Grid; actual: Grid; reserve: Record<string, number>; options: Option[];
  recommended: Option | null; cheapest: Option | null; best: Option | null; musts: Set<string>;
}

const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
const flat = (n: number) => Array<number>(WEEKS).fill(n);
const mapGrid = (g: Grid, f: (skill: string, row: number[]) => number[]): Grid =>
  Object.fromEntries(Object.entries(g).map(([s, r]) => [s, f(s, r)]));

export function sortLog(data: Data, set: Settings): Sorted[] {
  const items = new Map(data.items.map((i) => [i.code, i]));
  return data.log.map((l) => {
    const chargedBook: Book = l.charged === "RUN" ? "run" : "change";
    const about = l.about || (l.charged === "RUN" ? "" : l.charged);
    const rule = Object.hasOwn(set.rules, l.type) ? set.rules[l.type] : undefined;
    const done = (book: Book, reason: string, unsorted = false): Sorted => ({
      ...l, book, chargedBook, to: book === "run" ? "RUN" : about || "NONE", moved: book !== chargedBook, unsorted, reason,
    });
    if (!rule) return done(chargedBook, `"${l.type || "no type"}" has no rule yet, so the hours stay where they were charged.`, true);
    if (rule === "run") return done("run", `A ticket of the type "${l.type}" keeps the platform running.`);
    if (rule === "change")
      return done("change", about ? `A ticket of the type "${l.type}" adds something new to ${about}.` : `A ticket of the type "${l.type}" adds something new, but no approved item covers it.`);
    const item = items.get(about);
    if (!item) return done("run", `A ${l.type} in the platform itself is run work.`);
    if (item.state === "open" || item.live === null) return done("change", `${about} is not live yet, so its ${l.type}s belong to it.`);
    const end = item.live + set.warranty;
    return l.week <= end
      ? done("change", `${about} went live in week ${item.live}. Up to week ${end} its ${l.type}s belong to it.`)
      : done("run", `${about} went live in week ${item.live}. After week ${end} its ${l.type}s are run work.`);
  });
}

export function skillsOf(data: Data): string[] {
  return [...new Set([...data.people.map((p) => p.skill), ...data.items.flatMap((i) => (i.state === "open" ? Object.keys(i.needs) : []))])];
}

/** Run hours per skill for each week of the log, as they were charged or as the tickets say. */
export function history(data: Data, lines: Sorted[], as: "charged" | "sorted"): Grid {
  const skill = new Map(data.people.map((p) => [p.name, p.skill]));
  const weeks = Math.max(1, ...lines.map((l) => l.week));
  const out: Grid = Object.fromEntries(skillsOf(data).map((s) => [s, Array<number>(weeks).fill(0)]));
  for (const l of lines)
    if ((as === "charged" ? l.chargedBook : l.book) === "run") out[skill.get(l.person)!][l.week - 1] += l.hours;
  return out;
}

export function reserve(past: Grid, cover: Settings["cover"]): Record<string, number> {
  return Object.fromEntries(Object.entries(past).map(([s, r]) => {
    if (cover === "avg") return [s, sum(r) / r.length];
    const high = [...r].sort((a, b) => b - a);
    return [s, high[Math.min(cover, high.length - 1)]];
  }));
}

export function capacity(people: Person[], buys: Purchase[], skills: string[] = []): Grid {
  const out: Grid = Object.fromEntries(skills.map((s) => [s, flat(0)]));
  const add = (skill: string, hours: number, from: number, to: number) => {
    out[skill] ??= flat(0);
    for (let w = from; w <= Math.min(to, WEEKS); w++) out[skill][w - 1] += hours;
  };
  for (const p of people) add(p.skill, p.hours, 1, p.until);
  for (const b of buys) add(b.skill, b.hours, b.from, b.to);
  return out;
}

/** Puts items one after the other into the free hours; an earlier item always takes its hours first. */
export function place(order: Item[], free: Grid, freeze: number[], refund: boolean): Placement {
  const left = mapGrid(free, (_, r) => [...r]);
  const out: Placement = {};
  for (const item of order) placeOne(item, left, freeze, refund, out);
  return out;
}

function placeOne(item: Item, left: Grid, freeze: number[], refund: boolean, out: Placement): void {
  const used = Object.create(null) as Grid;
  const give = (p: Omit<Placed, "used">) => { out[item.code] = { ...p, used }; };
  const before = item.after ? out[item.after] : undefined;
  if (item.after && (!before || before.land === null)) return give({ land: null, start: null, why: "waits" });
  const first = before ? before.land! + 1 : 1;
  const rem: [string, number, number][] = Object.entries(item.needs).filter(([, n]) => n > 0).map(([s, n]) => [s, n, Math.ceil(n / item.minWeeks)]);
  let week = first;
  let start: number | null = null;
  for (; week <= WEEKS; week++) {
    for (const r of rem) {
      const row = left[r[0]];
      const take = row ? Math.min(r[1], r[2], row[week - 1]) : 0;
      if (take <= EPS) continue;
      start ??= week;
      row[week - 1] -= take;
      r[1] -= take;
      (used[r[0]] ??= flat(0))[week - 1] = take;
    }
    if (rem.every((r) => r[1] <= EPS)) break;
  }
  const worked = week <= WEEKS;
  let land = week;
  while (freeze.includes(land)) land++;
  if (land <= WEEKS) return give({ land, start, why: "" });
  if (refund && !item.must) {
    for (const [s, r] of Object.entries(used)) r.forEach((h, i) => { left[s][i] += h; });
    for (const s of Object.keys(used)) delete used[s];
  }
  if (worked) return give({ land: null, start, why: "freeze" });
  if (!rem.length) return give({ land: null, start, why: "duration" });
  const [skill, short] = rem.reduce((a, b) => (b[1] > a[1] ? b : a));
  const need = item.needs[skill];
  const tooLong = first + Math.ceil(need / Math.ceil(need / item.minWeeks)) - 1 > WEEKS;
  give({ land: null, start, why: tooLong ? "duration" : "hours", skill, need, got: Math.round((need - short) * 10) / 10 });
}

const worth = (items: Item[], p: Placement) => sum(items.map((i) => (p[i.code]?.land ? i.value * (YEAR - p[i.code].land!) : 0)));

/** The order of the free items that brings the most value: every order up to seven items, a swap search of at most `tries` orders above that. */
export function optimise(fixed: Item[], loose: Item[], free: Grid, freeze: number[], tries = Infinity): Item[] {
  const left = mapGrid(free, (_, r) => [...r]);
  const base: Placement = {};
  for (const i of fixed) placeOne(i, left, freeze, true, base);
  const copy = (g: Grid) => mapGrid(g, (_, r) => [...r]);

  if (loose.length <= FULL_SEARCH) {
    let best = -1;
    let found: Item[] = [];
    const walk = (chosen: Item[], rest: Item[], grid: Grid, placed: Placement, value: number) => {
      if (!rest.length && value > best + EPS) { best = value; found = chosen; }
      for (const item of rest) {
        const g = copy(grid);
        const p = { ...placed };
        placeOne(item, g, freeze, true, p);
        walk([...chosen, item], rest.filter((r) => r !== item), g, p, value + worth([item], p));
      }
    };
    walk([], loose, left, base, 0);
    return found;
  }

  const total = Object.fromEntries(Object.entries(left).map(([s, r]) => [s, sum(r)]));
  const share = (i: Item) => Math.max(EPS, ...Object.entries(i.needs).map(([s, n]) => n / Math.max(total[s] ?? 0, EPS)));
  let order = [...loose].sort((a, b) => b.value / share(b) - a.value / share(a));
  const score = (o: Item[]) => {
    const g = copy(left);
    const p = { ...base };
    for (const i of o) placeOne(i, g, freeze, true, p);
    return worth(o, p);
  };
  let best = score(order);
  for (let better = true; better && tries > 0; ) {
    better = false;
    for (let a = 0; a < order.length; a++)
      for (let b = a + 1; b < order.length && tries-- > 0; b++) {
        const next = [...order];
        [next[a], next[b]] = [next[b], next[a]];
        const v = score(next);
        if (v > best + EPS) { best = v; order = next; better = true; }
      }
  }
  return order;
}

/** The last 13 weeks of the log again: run work first, what does not fit waits for the next week, the rest is free for change. */
export function replayFree(past: Grid, cap: Grid): { free: Grid; backlog: Grid } {
  const backlog: Grid = {};
  const free = mapGrid(cap, (s, row) => {
    const weeks = (past[s] ?? [0]).slice(-WEEKS);
    let waiting = 0;
    backlog[s] = [];
    return row.map((hours, i) => {
      const need = weeks[i % weeks.length] + waiting;
      const served = Math.min(hours, need);
      waiting = need - served;
      backlog[s].push(waiting);
      return hours - served;
    });
  });
  return { free, backlog };
}

export function splitSpend(buys: Purchase[], base: Grid, need: Record<string, number>): { total: number; run: number; change: number } {
  const covered = mapGrid(base, (_, r) => [...r]);
  let total = 0;
  let run = 0;
  for (const b of buys)
    for (let w = b.from; w <= Math.min(b.to, WEEKS); w++) {
      covered[b.skill] ??= flat(0);
      const short = Math.max(0, (need[b.skill] ?? 0) - covered[b.skill][w - 1]);
      total += b.hours * b.rate;
      run += Math.min(short, b.hours) * b.rate;
      covered[b.skill][w - 1] += b.hours;
    }
  return { total, run, change: total - run };
}

/** What a fixed item waits for is fixed too, and is due no later than the item itself. */
function closure(open: Item[], codes: Iterable<string>): Map<string, number> {
  const byCode = new Map(open.map((i) => [i.code, i]));
  const due = new Map<string, number>();
  for (const code of codes) {
    let at = byCode.get(code);
    let latest = at?.due ?? WEEKS;
    while (at) {
      latest = Math.min(latest, at.due, due.get(at.code) ?? WEEKS);
      due.set(at.code, latest);
      at = at.after ? byCode.get(at.after) : undefined;
    }
  }
  return due;
}

function byDue(open: Item[], due: Map<string, number>): Item[] {
  const depth = (i: Item): number => {
    const b = i.after ? open.find((o) => o.code === i.after) : undefined;
    return b ? depth(b) + 1 : 0;
  };
  return open.filter((i) => due.has(i.code)).sort((a, b) => due.get(a.code)! - due.get(b.code)! || depth(a) - depth(b));
}

export function pick(options: Option[]): Option | null {
  let best: Option | null = null;
  for (const o of [...options].sort((a, b) => a.spend.total - b.spend.total || b.net - a.net))
    if (!best || o.net - best.net > CLEARLY * Math.abs(best.net)) best = o;
  return best;
}

export function evaluate(data: Data, set: Settings): Evaluation {
  const sorted = sortLog(data, set);
  const charged = history(data, sorted, "charged");
  const actual = history(data, sorted, "sorted");
  const need = reserve(actual, set.cover);
  const skills = skillsOf(data);
  const shipped = new Set(data.items.filter((i) => i.state === "shipped").map((i) => i.code));
  const mustDue = closure(data.items.filter((i) => i.state === "open"), data.items.filter((i) => i.state === "open" && i.must).map((i) => i.code));
  const open = data.items.filter((i) => i.state === "open").map((i) => ({
    ...i,
    must: mustDue.has(i.code),
    after: i.after && !shipped.has(i.after) ? i.after : null,
  }));
  const musts = byDue(open, mustDue);
  const kept = byDue(open, closure(open, open.filter((i) => set.choice[i.code] === "keep").map((i) => i.code))).filter((i) => !i.must);
  const fixed = [...musts, ...kept];
  const loose = open.filter((i) => !fixed.includes(i) && set.choice[i.code] !== "stop");
  const stopped = open.filter((i) => !fixed.includes(i) && !loose.includes(i));
  const byCode = new Map(open.map((i) => [i.code, i]));
  const base = capacity(data.people, [], skills);

  const tries = Math.ceil(TRIES / (skills.length * NEW_HELP_HOURS.length + 5));

  const judge = (id: string, kind: Option["kind"], buys: Purchase[]): Option => {
    const cap = capacity(data.people, buys, skills);
    const free = mapGrid(cap, (s, r) => r.map((h) => Math.max(0, h - need[s])));
    const uncovered = skills.flatMap((skill) => cap[skill].map((h, i) => ({ skill, week: i + 1, hours: need[skill] - h }))).filter((u) => u.hours > EPS);
    const past = replayFree(actual, cap);
    let order: Item[];
    let plan: Placement;
    if (kind === "published") {
      order = publishedOrder(open, mustDue);
      plan = Object.fromEntries(open.map((i) => [i.code, { land: i.due, start: null, why: "", used: {} } as Placed]));
    } else {
      order = [...fixed, ...optimise(fixed, loose, free, set.freeze, tries)];
      plan = place(order, free, set.freeze, true);
      for (const i of stopped) plan[i.code] = { land: null, start: null, why: "stopped", used: {} };
    }
    const started = order.filter((i) => i.must || plan[i.code].land !== null);
    const replay = place(started, past.free, set.freeze, false);
    for (const i of open) replay[i.code] ??= { land: null, start: null, why: "not started", used: {} };

    const faults: string[] = [];
    for (const m of musts) {
      const late = (p: Placed) => p.land === null || p.land > mustDue.get(m.code)!;
      const when = (p: Placed) => (p.land === null ? "does not land this quarter" : `lands in week ${p.land}`);
      const due = mustDue.get(m.code)!;
      if (late(plan[m.code])) faults.push(`${m.code} must land by week ${due} and ${when(plan[m.code])}.`);
      else if (late(replay[m.code])) faults.push(`${m.code} must land by week ${due}. In the replay it ${when(replay[m.code])}.`);
    }
    if (kind !== "published" && uncovered.length) {
      const u = uncovered[0];
      const most = Math.max(...uncovered.filter((x) => x.skill === u.skill).map((x) => x.hours));
      faults.push(`From week ${u.week} on, ${u.skill} is short of up to ${Math.round(most * 10) / 10} hours a week for run work alone.`);
    }
    if (kind === "published") {
      const broken = open.filter((i) => { const l = replay[i.code].land; return l === null || l > i.due; }).length;
      if (broken) faults.push(`${broken} of ${open.length} dates break in the replay.`);
    }
    const spend = splitSpend(buys, base, need);
    const used = (skill: string, i: number) => sum(Object.values(plan).map((p) => p.used[skill]?.[i] ?? 0));
    const idle = sum(buys.flatMap((b) => cap[b.skill].map((_, i) => (i + 1 < b.from || i + 1 > b.to ? 0 : Math.min(b.hours, Math.max(0, free[b.skill][i] - used(b.skill, i)))))));
    const overCap = spend.total > set.cap + EPS;
    const value = worth([...byCode.values()], replay);
    return { id, kind, buys, spend, order: order.map((i) => i.code), loose: loose.map((i) => i.code), plan, replay, free, replayFree: past.free, cap, uncovered, backlog: past.backlog, faults, idle, overCap, value, net: value - spend.total, ok: !faults.length && !overCap };
  };

  const better = (a: Option, b: Option) =>
    Number(b.ok) - Number(a.ok) || a.faults.length - b.faults.length || Number(a.overCap) - Number(b.overCap) || b.net - a.net || a.spend.total - b.spend.total;

  const extensions = data.people
    .filter((p) => p.kind === "contractor" && p.until < WEEKS)
    .sort((a, b) => a.until - b.until)
    .slice(0, 3)
    .map((p) => ({ skill: p.skill, hours: p.hours, from: p.until + 1, to: WEEKS, rate: p.rate, who: p.name }));
  const options = [judge("published", "published", []), judge("none", "none", [])];
  for (const e of extensions) options.push(judge(`extend:${e.who}`, "extend", [e]));
  const adds = skills
    .flatMap((skill) => NEW_HELP_HOURS.map((hours) => judge(`add:${skill}:${hours}`, "add", [{ skill, hours, from: FIRST_WEEK_OF_NEW_HELP, to: WEEKS, rate: set.rate }])))
    .sort(better);
  const works = adds.filter((o) => !o.faults.length);
  const cheap = [...works].sort((a, b) => a.spend.total - b.spend.total || b.net - a.net)[0];
  const skill = (pick(works) ?? adds[0]).buys[0].skill;
  const listed = adds.filter((o) => o === cheap || (works.length ? works.includes(o) && o.buys[0].skill === skill : o === adds[0]));
  options.push(...listed.sort((a, b) => a.spend.total - b.spend.total));
  if (extensions.length && options.every((o) => o.faults.length)) options.push(judge("both", "both", [...extensions, ...adds[0].buys]));

  const real = options.filter((o) => o.kind !== "published");
  const sound = real.filter((o) => !o.faults.length);
  return {
    sorted, charged, actual, reserve: need, options, musts: new Set(mustDue.keys()),
    recommended: pick(sound.filter((o) => o.ok)),
    best: pick(sound),
    cheapest: [...sound].sort((a, b) => a.spend.total - b.spend.total || b.net - a.net)[0] ?? null,
  };
}

/** What happens in the plan when a late item of the tool's own order goes first. Null when it is not late, not the tool's to order or would not land earlier. */
export function instead(data: Data, set: Settings, o: Option, code: string): { land: number; loss: number; plan: Placement } | null {
  const raw = new Map(data.items.map((i) => [i.code, i]));
  const now = o.plan[code];
  if (o.kind === "published" || now?.land == null || now.land <= raw.get(code)!.due || set.choice[code]) return null;
  const at = o.order.indexOf(code);
  const first = o.order.findIndex((c) => o.loose.includes(c));
  if (first < 0 || at <= first || !o.loose.includes(code)) return null;
  const lead = [code];
  for (let b = raw.get(code)!.after; b && o.loose.includes(b); b = raw.get(b)!.after) lead.unshift(b);
  const order = [...o.order.slice(0, first), ...lead, ...o.order.slice(first).filter((c) => !lead.includes(c))];
  const items = order.map((c) => {
    const i = raw.get(c)!;
    return { ...i, must: o.order.indexOf(c) < first && (i.must || set.choice[c] !== "keep"), after: i.after && raw.get(i.after)!.state === "open" ? i.after : null };
  });
  const plan = place(items, o.free, set.freeze, true);
  if (plan[code].land === null || plan[code].land! >= now.land) return null;
  return { land: plan[code].land, loss: worth(items, o.plan) - worth(items, plan), plan };
}

/** The dates as announced: what must land first, then by date, and nothing is left out. */
export function publishedOrder(open: Item[], mustDue: Map<string, number>): Item[] {
  const rest = byDue(open, closure(open, open.map((i) => i.code))).filter((i) => !mustDue.has(i.code));
  return [...byDue(open, mustDue), ...rest];
}

/** Where the announced dates end up when run work takes the average of the given history. */
export function forecast(data: Data, set: Settings, past: Grid): Placement {
  const shipped = new Set(data.items.filter((i) => i.state === "shipped").map((i) => i.code));
  const raw = data.items.filter((i) => i.state === "open");
  const due = closure(raw, raw.filter((i) => i.must).map((i) => i.code));
  const open = raw.map((i) => ({ ...i, must: due.has(i.code), after: i.after && !shipped.has(i.after) ? i.after : null }));
  const need = reserve(past, "avg");
  const free = mapGrid(capacity(data.people, [], skillsOf(data)), (s, r) => r.map((h) => Math.max(0, h - need[s])));
  return place(publishedOrder(open, due), free, set.freeze, false);
}
