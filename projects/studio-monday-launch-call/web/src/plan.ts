import { addWorkdays, weeksLate } from "./dates.ts";
import { forecast } from "./forecast.ts";
import type { Forecast } from "./forecast.ts";
import { CHECK_WEEKS, simulate } from "./schedule.ts";
import type { Load } from "./schedule.ts";
import { CRAFTS, PREP_CRAFTS, REVIEWERS } from "./types.ts";
import type { Expected, Job, Part, Plan, Studio, Way } from "./types.ts";

export const FREELANCE_WEEKS = 4;
export const MOST_FREELANCERS = 2;
const HOURS_A_DAY = 7;
/** Up to this many launches every order is tried; above it, only orders with one launch moved. */
const ALL_ORDERS = 6;
const MOST_CHOICES = 20_000;
const MOST_RUNS = 600_000;
const NO_ONE = CRAFTS.map(() => 0);

export interface Result {
  launch: string | null;
  late: number;
  lateCost: number;
  /** No launch at all, or a fixed date missed. */
  broken: boolean;
  waited: number[];
  used: number[][];
}

export interface Outcome {
  runs: Record<string, Result>;
  /** Launches that do not happen or miss a fixed date, and one more when there are too few reviewers. */
  broken: number;
  shortOfReviewers: boolean;
  cost: { late: number; held: number; checks: number; freelance: number; total: number };
}

export const signed = (s: Studio) => s.jobs.filter((j) => j.signed);
export const asFiled = (s: Studio): Plan => ({ order: signed(s).map((j) => j.name), ways: {}, freelance: [...NO_ONE] });
export const checkDays = (p: Part) => (p.outputs * p.minutes) / 60 / HOURS_A_DAY;
export const heldFee = (j: Job, p: Part) => Math.round((j.fee * p.share) / 100);
export const checkCost = (s: Studio, p: Part) => Math.round(checkDays(p) * CHECK_WEEKS * s.crew.rate[REVIEWERS]);
export const freelanceCost = (s: Studio, c: number) => FREELANCE_WEEKS * 5 * s.crew.rate[c];
export const look = (j: Job, p: Part, expected: Expected = {}): Forecast => forecast(p, j.planned, expected[p.key]);

export function load(j: Job, ways: Record<string, Way>, expected: Expected = {}, extra = 0): Load {
  const parts = j.parts.filter((p) => ways[p.key] !== "hold");
  const open = parts.filter((p) => !ways[p.key]).map((p) => look(j, p, expected).rounds ?? Infinity);
  const all = j.parts.length ? (parts.length ? Math.max(0, ...open) : Infinity) : j.planned;
  const weekly = j.need.map((d) => (d * 5) / j.roundDays);
  return {
    rounds: all > 0 ? all + extra : 0,
    roundWeeks: j.roundDays / 5,
    need: weekly,
    prepWeeks: j.prepDays / 5,
    prepNeed: weekly.map((d, c) => (PREP_CRAFTS.includes(c) ? d : 0)),
    approvalDays: j.approvalDays,
    checkDays: parts.filter((p) => ways[p.key] === "check").reduce((sum, p) => sum + checkDays(p), 0),
  };
}

function crewOf(s: Studio, freelance: number[]) {
  const weeks = Array.from({ length: 52 }, (_, w) =>
    s.crew.days.map((d, c) => d + (w >= s.crew.lead[c] && w < s.crew.lead[c] + FREELANCE_WEEKS ? 5 * freelance[c] : 0)));
  return (w: number) => weeks[w];
}

function result(s: Studio, j: Job, launch: number | null, waited: number[], used: number[][]): Result {
  const day = launch === null ? null : addWorkdays(s.monday, launch);
  const late = day ? weeksLate(j.promised, day) : 0;
  return { launch: day, late, lateCost: late * j.lateCost, broken: j.signed && (!day || (j.fixed && late > 0)), waited, used };
}

function paid(s: Studio, plan: Plan) {
  const of = (way: Way, price: (j: Job, p: Part) => number) =>
    signed(s).reduce((sum, j) => sum + j.parts.reduce((a, p) => a + (plan.ways[p.key] === way ? price(j, p) : 0), 0), 0);
  return {
    held: of("hold", heldFee),
    checks: of("check", (_, p) => checkCost(s, p)),
    freelance: plan.freelance.reduce((sum, n, c) => sum + n * freelanceCost(s, c), 0),
  };
}

/** What happens to every launch under a plan. Unsigned work always comes last. `extra` adds test rounds to a job. */
export function outcome(s: Studio, plan: Plan, expected: Expected = {}, extra: Record<string, number> = {}): Outcome {
  const jobs = [...plan.order.map((n) => s.jobs.find((j) => j.name === n)!), ...s.jobs.filter((j) => !j.signed)];
  const { runs, shortOfReviewers } = simulate(
    jobs.map((j) => load(j, plan.ways, expected, extra[j.name] ?? 0)), crewOf(s, plan.freelance), true);
  const all = jobs.map((j, i) => [j.name, result(s, j, runs[i].launch, runs[i].waited, runs[i].used)] as const);
  const mine = all.filter((_, i) => jobs[i].signed).map(([, r]) => r);
  const late = mine.reduce((sum, r) => sum + r.lateCost, 0);
  const rest = paid(s, plan);
  return {
    runs: Object.fromEntries(all),
    broken: mine.filter((r) => r.broken).length + (shortOfReviewers ? 1 : 0),
    shortOfReviewers,
    cost: { late, ...rest, total: late + rest.held + rest.checks + rest.freelance },
  };
}

export type Verdict =
  | { kind: "holds" }
  /** Every part is held, so nothing is left to launch. */
  | { kind: "empty" }
  /** At least one part does not get to its bar. */
  | { kind: "stuck"; parts: string[] }
  /** It would hold with the whole studio on it; this craft is what it waits for longest. */
  | { kind: "people"; craft: number; weeks: number; late: number }
  /** Late even with the whole studio on it. */
  | { kind: "time"; late: number };

export function judge(s: Studio, plan: Plan, o: Outcome, name: string, expected: Expected = {}): Verdict {
  const j = s.jobs.find((x) => x.name === name)!;
  const run = o.runs[name];
  if (run.launch && !run.late) return { kind: "holds" };
  if (j.parts.length && j.parts.every((p) => plan.ways[p.key] === "hold")) return { kind: "empty" };
  const parts = j.parts.filter((p) => !plan.ways[p.key] && look(j, p, expected).stuck).map((p) => p.key);
  if (parts.length) return { kind: "stuck", parts };
  const alone = result(s, j, simulate([load(j, plan.ways, expected)], crewOf(s, plan.freelance)).runs[0].launch, [], []);
  if (alone.launch && alone.late) return { kind: "time", late: run.late };
  const craft = run.waited.indexOf(Math.max(...run.waited));
  return { kind: "people", craft, weeks: run.waited[craft], late: run.late };
}

function* permutations(list: number[]): Generator<number[]> {
  if (list.length < 2) return yield list;
  for (let i = 0; i < list.length; i++) {
    for (const rest of permutations([...list.slice(0, i), ...list.slice(i + 1)])) yield [list[i], ...rest];
  }
}

function orders(jobs: Job[]): number[][] {
  const filed = jobs.map((_, i) => i);
  if (jobs.length <= ALL_ORDERS) return [...permutations(filed)];
  const byDate = [...filed].sort((a, b) => (jobs[a].promised < jobs[b].promised ? -1 : jobs[a].promised > jobs[b].promised ? 1 : a - b));
  const seen = new Map<string, number[]>();
  for (const start of [filed, byDate]) {
    for (const from of filed) {
      for (const to of filed) {
        const next = [...start];
        next.splice(to, 0, ...next.splice(from, 1));
        seen.set(next.join(), next);
      }
    }
  }
  return [...seen.values()];
}

const swaps = (order: number[]) => order.reduce((sum, a, i) => sum + order.slice(i + 1).filter((b) => b < a).length, 0);

/** A client who will not move a date turns it into a fixed one. */
export const firm = (s: Studio, refused: string[]): Studio =>
  ({ ...s, jobs: s.jobs.map((j) => (refused.includes(`late:${j.name}`) ? { ...j, fixed: true } : j)) });

export interface Found {
  studio: Studio;
  plan: Plan;
  outcome: Outcome;
  tried: number;
  /** False when the data was too large to try every plan. */
  complete: boolean;
}

/**
 * The plan that breaks the fewest launches and, among those, costs least. Choices are sorted by what they
 * must cost at best (each launch alone with the whole crew), so the search can stop once nothing cheaper is left.
 */
export function find(given: Studio, expected: Expected = {}, refused: string[] = []): Found {
  const no = new Set(refused);
  const s = firm(given, refused);
  const jobs = signed(s);
  const ranked = orders(jobs).map((o) => ({ o, swaps: swaps(o) })).sort((a, b) => a.swaps - b.swaps);
  let complete = jobs.length <= ALL_ORDERS;

  const choices = (onlyStuck: boolean) => jobs.map((j) => {
    let list: Record<string, Way>[] = [{}];
    for (const p of j.parts) {
      const f = look(j, p, expected);
      if (f.rounds === 0 || (onlyStuck && !f.stuck)) continue;
      const ways = p.ways.filter((w) => !no.has(`${w}:${p.key}`));
      list = list.flatMap((sofar) => [sofar, ...ways.map((w) => ({ ...sofar, [p.key]: w }))]);
    }
    return list;
  });
  const hands: number[][] = [];
  const book = (c: number, left: number, sofar: number[]) => {
    if (c === CRAFTS.length) return void hands.push(sofar);
    for (let n = 0; n <= (no.has(`free:${c}`) ? 0 : left); n++) book(c + 1, left - n, [...sofar, n]);
  };
  book(0, MOST_FREELANCERS, []);
  const size = (lists: unknown[][]) => lists.reduce((n, l) => n * l.length, hands.length);
  let perJob = choices(false);
  if (size(perJob) > MOST_CHOICES) {
    complete = false;
    perJob = choices(true);
  }

  interface Choice { picks: number[]; hand: number; fixedCost: number; floor: number; broken: number; moves: number }
  const loads = perJob.map((list, i) => list.map((ways) => load(jobs[i], ways, expected)));
  const all: Choice[] = [];
  hands.forEach((freelance, hand) => {
    const crew = crewOf(s, freelance);
    const booked = freelance.reduce((sum, n, c) => sum + n * freelanceCost(s, c), 0);
    const alone = perJob.map((list, i) => list.map((ways, k) => {
      const r = result(s, jobs[i], simulate([loads[i][k]], crew).runs[0].launch, [], []);
      const way = paid(s, { order: [], ways, freelance: NO_ONE });
      return { cost: way.held + way.checks, late: r.lateCost, broken: r.broken ? 1 : 0 };
    }));
    const walk = (i: number, picks: number[], cost: number, late: number, broken: number) => {
      if (i === jobs.length) {
        const moves = picks.reduce((n, k, x) => n + Object.keys(perJob[x][k]).length, 0) + freelance.reduce((a, b) => a + b, 0);
        all.push({ picks, hand, fixedCost: cost, floor: cost + late, broken, moves });
        return;
      }
      alone[i].forEach((a, k) => {
        if (all.length < MOST_CHOICES) walk(i + 1, [...picks, k], cost + a.cost, late + a.late, broken + a.broken);
        else complete = false;
      });
    };
    walk(0, [], booked, 0, 0);
  });
  all.sort((a, b) => a.broken - b.broken || a.floor - b.floor || a.moves - b.moves);

  let best = { broken: Infinity, cost: Infinity, choice: all[0], order: ranked[0].o };
  let tried = 0;
  search: for (const choice of all) {
    if (choice.broken > best.broken || (choice.broken === best.broken && choice.floor >= best.cost)) continue;
    const crew = crewOf(s, hands[choice.hand]);
    const mine = choice.picks.map((k, i) => loads[i][k]);
    for (const { o } of ranked) {
      if (tried >= MOST_RUNS) {
        complete = false;
        break search;
      }
      tried += 1;
      const { runs, shortOfReviewers } = simulate(o.map((i) => mine[i]), crew);
      let cost = choice.fixedCost;
      let broken = shortOfReviewers ? 1 : 0;
      o.forEach((i, at) => {
        const r = result(s, jobs[i], runs[at].launch, [], []);
        cost += r.lateCost;
        if (r.broken) broken += 1;
      });
      if (broken < best.broken || (broken === best.broken && cost < best.cost)) best = { broken, cost, choice, order: o };
    }
  }
  const plan: Plan = {
    order: best.order.map((i) => jobs[i].name),
    ways: Object.assign({}, ...best.choice.picks.map((k, i) => perJob[i][k])) as Record<string, Way>,
    freelance: hands[best.choice.hand],
  };
  return { studio: s, plan, outcome: outcome(s, plan, expected), tried, complete };
}

export interface Step {
  kind: "order" | Way | "free" | "late";
  /** What `find` takes to rule this step out; empty for the order of work. */
  refuse: string;
  job?: string;
  part?: string;
  craft?: number;
  count?: number;
  cost: number;
  /** Launches that break or slip further when only this step is left out. */
  without: string[];
  /** Those of them that then have no date at all. */
  noDate: string[];
}

export function steps(filed: Studio, found: { studio: Studio; plan: Plan; outcome: Outcome }, expected: Expected = {}): Step[] {
  const { studio: s, plan } = found;
  const worse = (other: Plan) => {
    const o = outcome(s, other, expected);
    const names = plan.order.filter((n) => {
      const [a, b] = [found.outcome.runs[n], o.runs[n]];
      return (b.broken && !a.broken) || b.late > a.late;
    });
    return { without: names, noDate: names.filter((n) => !o.runs[n].launch) };
  };
  const list: Step[] = [];
  const first = asFiled(filed).order;
  if (first.join("\n") !== plan.order.join("\n")) {
    list.push({ kind: "order", refuse: "", cost: 0, ...worse({ ...plan, order: first }) });
  }
  for (const j of signed(s)) {
    for (const p of j.parts) {
      const way = plan.ways[p.key];
      if (!way) continue;
      const { [p.key]: _, ...ways } = plan.ways;
      list.push({
        kind: way, refuse: `${way}:${p.key}`, job: j.name, part: p.key,
        cost: way === "hold" ? heldFee(j, p) : checkCost(s, p), ...worse({ ...plan, ways }),
      });
    }
  }
  plan.freelance.forEach((count, craft) => {
    if (!count) return;
    list.push({
      kind: "free", refuse: `free:${craft}`, craft, count, cost: count * freelanceCost(s, craft),
      ...worse({ ...plan, freelance: plan.freelance.map((n, c) => (c === craft ? 0 : n)) }),
    });
  });
  for (const j of signed(s)) {
    const r = found.outcome.runs[j.name];
    if (r.launch && r.late) list.push({ kind: "late", refuse: `late:${j.name}`, job: j.name, cost: r.lateCost, without: [], noDate: [] });
  }
  return list;
}

/** What one more test round of `name` does: the launches that slip, and those of them that miss a fixed date. */
export interface Slip { name: string; hit: string[]; fixedMissed: string[]; extra: number }

/** For each launch with test rounds to go: which launches break or slip if it needs one more than forecast. */
export function oneMoreRound(s: Studio, plan: Plan, o: Outcome, expected: Expected = {}): Slip[] {
  return plan.order.flatMap((name) => {
    const l = load(s.jobs.find((j) => j.name === name)!, plan.ways, expected);
    if (!l.rounds || l.rounds === Infinity) return [];
    const next = outcome(s, plan, expected, { [name]: 1 });
    const hit = plan.order.filter((n) => next.runs[n].late > o.runs[n].late);
    return [{ name, hit, extra: next.cost.total - o.cost.total, fixedMissed: hit.filter((n) => next.runs[n].broken) }];
  });
}

/** The usual answers to a late launch, each at its best, with nothing else changed. */
export function usual(s: Studio, expected: Expected = {}) {
  const filed = asFiled(s);
  const byDate = [...signed(s)].sort((a, b) => (a.promised < b.promised ? -1 : a.promised > b.promised ? 1 : 0)).map((j) => j.name);
  let two = { plan: filed, outcome: outcome(s, filed, expected), better: false };
  for (let a = 0; a < CRAFTS.length; a++) {
    for (let b = a; b < CRAFTS.length; b++) {
      const plan = { ...filed, freelance: CRAFTS.map((_, c) => (c === a ? 1 : 0) + (c === b ? 1 : 0)) };
      const o = outcome(s, plan, expected);
      const beats = o.broken < two.outcome.broken || (o.broken === two.outcome.broken && o.cost.total < two.outcome.cost.total);
      if (!two.better || beats) two = { plan, outcome: o, better: true };
    }
  }
  const dated = { ...filed, order: byDate };
  return {
    asIs: { plan: filed, outcome: outcome(s, filed, expected) },
    byDate: { plan: dated, outcome: outcome(s, dated, expected) },
    two: { plan: two.plan, outcome: two.outcome },
  };
}

/** Days asked of each craft, week by week, if every signed launch ran at full pace. */
export function asked(s: Studio, plan: Plan, weeks: number, expected: Expected = {}): number[][] {
  const table = CRAFTS.map(() => new Array<number>(weeks).fill(0));
  for (const j of signed(s)) {
    const l = load(j, plan.ways, expected);
    if (l.rounds === Infinity) l.rounds = weeks;
    const { runs } = simulate([l], () => CRAFTS.map(() => 1e6), true);
    runs[0].used.forEach((used, w) => {
      if (w < weeks) used.forEach((d, c) => (table[c][w] += d));
    });
    const launch = runs[0].launch;
    if (launch !== null && l.checkDays) {
      const from = Math.floor(launch / 5);
      for (let w = from; w < Math.min(weeks, from + CHECK_WEEKS); w++) table[REVIEWERS][w] += l.checkDays;
    }
  }
  return table;
}
