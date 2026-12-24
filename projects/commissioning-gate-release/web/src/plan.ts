import { dayAfter, workdays } from "./days";
import { judge, workFor, type Hours, type Judged } from "./evidence";
import type { Data, Gate, Person } from "./types";

export type Mode = "go" | "work" | "split" | "move";
export interface Option { mode: Mode; cost: number; possible: boolean; text: string }
export interface GatePlan {
  gate: Gate; judged: Judged; mode: Mode; cost: number; lateDays: number; readyDate: string | null; testDate: string | null;
  firstTests: string[]; needsVisit: string[]; hours: Hours; options: Option[]; asReported: number; asReportedCapped: boolean; tight: string; noRunner: boolean; freeToMove: boolean; decideBy: string;
}
export interface PersonPlan { person: Person; at: string; travels: boolean; work: Hours }
export interface Plan { gates: GatePlan[]; people: PersonPlan[]; travel: number; total: number; asReported: number }

export const HORIZON = 60;
const EPS = 1e-9;

interface First { tests: string[]; blockedHours: number; need: number[] }
interface Case { gate: Gate; judged: Judged; index: number; need: number[]; hours: Hours; firsts: First[]; testHours: number; empty: boolean; free: boolean; lanes: number }
interface Member { mask: number; perDay: number; delay: number; certified: boolean }
interface Outcome { mode: Mode; cost: number; days: number | null; first: First | null; split: number | null; move: number; noRunner: boolean }

/** need[S] = hours in any of the lanes in set S. */
function sums(h: Hours, lanes: string[]): number[] {
  return Array.from({ length: 1 << lanes.length }, (_, s) => lanes.reduce((n, l, i) => n + (s >> i & 1 ? h[l] ?? 0 : 0), 0));
}

/** Every set of tests that could make up a first visit: a test only with all the tests it comes after. */
function firstVisits(d: Data, j: Judged, lanes: string[]): First[] {
  const order: Judged["tests"] = [];
  const add = (t: Judged["tests"][number]) => {
    if (order.includes(t)) return;
    t.test.after.forEach((a) => add(j.tests.find((x) => x.test.id === a)!));
    order.push(t);
  };
  j.tests.forEach(add);
  const total = order.reduce((n, t) => n + t.test.hours, 0);
  const found = new Map<string, First>();
  const chosen = new Set<string>();
  const walk = (i: number) => {
    if (i === order.length) {
      if (!chosen.size) return;
      const inside = order.filter((t) => chosen.has(t.test.id));
      const need = sums(workFor(d, j, inside.flatMap((t) => t.gaps)).hours, lanes);
      const blockedHours = total - inside.reduce((n, t) => n + t.test.hours, 0);
      const key = need.join();
      const old = found.get(key);
      if (!old || blockedHours < old.blockedHours) found.set(key, { tests: j.tests.filter((t) => chosen.has(t.test.id)).map((t) => t.test.id), blockedHours, need });
      return;
    }
    const t = order[i];
    if (t.test.after.every((a) => chosen.has(a))) { chosen.add(t.test.id); walk(i + 1); chosen.delete(t.test.id); }
    if (!t.ready) walk(i + 1);
  };
  walk(0);
  const list = [...found.values()].sort((a, b) => a.blockedHours - b.blockedHours);
  return list.filter((a, i) => !list.slice(0, i).some((b) => b.need.every((n, s) => n <= a.need[s] + EPS)));
}

function casesOf(d: Data, lanes: string[]): Case[] {
  return d.gates.map((gate) => {
    const judged = judge(d, gate.id);
    const { hours } = workFor(d, judged, judged.tests.flatMap((t) => t.gaps));
    const index = workdays(d.today, gate.date);
    const testHours = judged.tests.reduce((n, t) => n + t.test.hours, 0);
    const empty = !Object.keys(hours).length;
    const used = new Set(d.points.filter((p) => p.gate === gate.id && judged.needed.has(p.id)).map((p) => p.on));
    const own = new Set(d.parts.filter((p) => p.gate === gate.id && used.has(p.id)).map((p) => p.lane));
    return { gate, judged, index, hours, lanes: lanes.reduce((m, l, i) => (own.has(l) ? m | (1 << i) : m), 0), need: sums(hours, lanes), firsts: empty ? [] : firstVisits(d, judged, lanes), testHours, empty, free: index >= gate.noticeDays };
  });
}

/** Who can work here. A trainee counts at part pace, only in lanes where a certified person is on the same site. */
function crew(d: Data, lanes: string[], people: Person[], gate: string): Member[] {
  const mask = (list: string[]) => list.reduce((m, l) => (lanes.includes(l) ? m | (1 << lanes.indexOf(l)) : m), 0);
  const delay = (p: Person) => (p.home === gate ? 0 : d.rules.travelDays);
  const certified = people.filter((p) => p.certified.length && p.hours > 0);
  const here = certified.reduce((m, p) => m | mask(p.certified.map((c) => c.lane)), 0);
  const members = certified.map((p) => ({ mask: mask(p.certified.map((c) => c.lane)), perDay: p.hours, delay: delay(p), certified: true }));
  for (const p of people) {
    if (!p.certified.length) members.push({ mask: mask(p.training) & here, perDay: p.hours * d.rules.traineePace, delay: delay(p), certified: false });
  }
  return members;
}

/** cap[S] = hours that people with any lane in S can give in `days` working days. */
const capacity = (crewed: Member[], size: number, days: number) =>
  Array.from({ length: size }, (_, s) => crewed.reduce((n, m) => n + (m.mask & s ? m.perDay * Math.max(0, days - m.delay) : 0), 0));

/** The work can be shared out if no set of lanes needs more hours than the people who hold one of them can give. */
const fits = (need: number[], cap: number[]) => need.every((n, s) => n <= cap[s] + EPS);

function daysNeeded(need: number[], crewed: Member[]): number | null {
  if (!fits(need, capacity(crewed, need.length, HORIZON))) return null;
  let lo = 0, hi = HORIZON;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (fits(need, capacity(crewed, need.length, mid))) hi = mid; else lo = mid + 1;
  }
  return lo;
}

/** The first visit's work is done by day `index`, and all of it by day `end`. */
function fitsBoth(first: number[], all: number[], crewed: Member[], index: number, end: number): boolean {
  const early = capacity(crewed, all.length, index), late = capacity(crewed, all.length, end);
  for (let a = 0; a < all.length; a++) {
    for (let b = 0; b < all.length; b++) {
      if (first[a] + all[b] - first[b] > early[a | b] + late[b] - early[b] + EPS) return false;
    }
  }
  return true;
}

function outcome(c: Case, crewed: Member[]): Outcome {
  const { gate, index } = c;
  const lateCost = (n: number | null) => Math.max(0, (n ?? HORIZON) - index) * gate.lateDay;
  const cancel = c.free ? 0 : gate.mobilise + c.testHours * gate.crewRate;
  if (!crewed.some((m) => m.certified && m.mask & c.lanes && m.delay <= index)) {
    const move = cancel + lateCost(null);
    return { mode: "move", cost: move, days: null, first: null, split: null, move, noRunner: true };
  }
  const noRunner = false;
  if (c.empty) return { mode: "go", cost: 0, days: 0, first: null, split: null, move: cancel, noRunner };
  const days = daysNeeded(c.need, crewed);
  const move = cancel + lateCost(days);
  if (days !== null && days <= index) return { mode: "work", cost: 0, days, first: null, split: null, move, noRunner };

  let best: { cost: number; first: First; days: number | null } | null = null;
  const early = capacity(crewed, c.need.length, index);
  for (const first of c.firsts) {
    // With enough notice the crew is booked for the short visit, so nobody stands idle.
    const base = gate.mobilise + (c.free ? 0 : first.blockedHours * gate.crewRate);
    if (best && base + lateCost(days) >= best.cost) break;
    if (!fits(first.need, early)) continue;
    let end = days;
    if (end !== null) {
      while (end < HORIZON && !fitsBoth(first.need, c.need, crewed, index, end)) end++;
      if (end === HORIZON && !fitsBoth(first.need, c.need, crewed, index, end)) continue;
    }
    const cost = base + lateCost(end);
    if (!best || cost < best.cost) best = { cost, first, days: end };
  }
  if (best && best.cost < move) return { mode: "split", cost: best.cost, days: best.days, first: best.first, split: best.cost, move, noRunner };
  return { mode: "move", cost: move, days, first: null, split: best?.cost ?? null, move, noRunner };
}

const lanesOf = (d: Data) => [...new Set([...d.parts.map((p) => p.lane), "OT"])].sort();

interface Placed { cost: number; at: string[] }

/** The cheapest way to place people, exact: every group of people is priced at every gate. */
function place(d: Data, cases: Case[], lanes: string[], known = new Map<Case, Float64Array>()): Placed {
  const n = d.people.length, size = 1 << n;
  let best = new Float64Array(size).fill(Infinity);
  best[0] = 0;
  const picks: Int32Array[] = [];
  for (const c of cases) {
    const id = c.gate.id;
    let must = 0, may = 0;
    d.people.forEach((p, i) => {
      if (p.sendTo === id) must |= 1 << i;
      if (!p.sendTo || p.sendTo === id) may |= 1 << i;
    });
    const price = known.get(c) ?? new Float64Array(size).fill(Infinity);
    if (!known.has(c)) for (let s = 0; s < size; s++) {
      if ((s & must) !== must || (s & ~may)) continue;
      const here = d.people.filter((_, i) => s >> i & 1);
      price[s] = outcome(c, crew(d, lanes, here, id)).cost + here.filter((p) => p.home !== id).length * d.rules.travelCost;
    }
    known.set(c, price);
    const next = new Float64Array(size).fill(Infinity), pick = new Int32Array(size);
    for (let used = 0; used < size; used++) {
      for (let s = used; ; s = (s - 1) & used) {
        const cost = best[used ^ s] + price[s];
        if (cost < next[used] - EPS) { next[used] = cost; pick[used] = s; }
        if (!s) break;
      }
    }
    best = next;
    picks.push(pick);
  }
  let used = 0;
  for (let s = 1; s < size; s++) if (best[s] < best[used] - EPS) used = s;
  const cost = best[used];
  const at = d.people.map((p) => (d.gates.some((g) => g.id === p.home) ? p.home : ""));
  for (let g = cases.length - 1; g >= 0; g--) {
    const s = picks[g][used];
    d.people.forEach((_, i) => { if (s >> i & 1) at[i] = cases[g].gate.id; });
    used ^= s;
  }
  return { cost, at };
}

/** Shares the hours out to people: a small maximum flow, lane by lane. */
function shareOut(d: Data, lanes: string[], hours: Hours, people: Person[], gate: string, days: number): Hours[] {
  const others = people.filter((o) => o.certified.length);
  const single = people.map((p): Member => p.hours > 0
    ? crew(d, lanes, p.certified.length ? [p] : [...others, p], gate).at(-1)! : { mask: 0, perDay: 0, delay: 0, certified: false });
  const left = single.map((m) => m.perDay * Math.max(0, days - m.delay));
  const give: Hours[] = people.map(() => ({}));
  for (const lane of lanes) {
    let need = hours[lane] ?? 0;
    while (need > 1e-6) {
      const from = new Map<string, { person: number; lane: string }>();
      const seen = new Set<number>();
      const queue = [lane];
      let end = -1;
      search: while (queue.length) {
        const l = queue.shift()!;
        for (let i = 0; i < people.length; i++) {
          if (seen.has(i) || !(single[i].mask >> lanes.indexOf(l) & 1)) continue;
          seen.add(i);
          from.set(`p${i}`, { person: i, lane: l });
          if (left[i] > 1e-6) { end = i; break search; }
          for (const other of Object.keys(give[i])) {
            if (give[i][other] > 1e-6 && other !== lane && !from.has(other)) { from.set(other, { person: i, lane: l }); queue.push(other); }
          }
        }
      }
      if (end < 0) break;
      const steps: { person: number; add: string; drop: string }[] = [];
      let person = end, amount = Math.min(need, left[end]), drop = "";
      for (;;) {
        const l = from.get(`p${person}`)!.lane;
        steps.push({ person, add: l, drop });
        if (l === lane) break;
        person = from.get(l)!.person;
        drop = l;
        amount = Math.min(amount, give[person][l]);
      }
      left[end] -= amount;
      need -= amount;
      for (const s of steps) {
        give[s.person][s.add] = (give[s.person][s.add] ?? 0) + amount;
        if (s.drop) give[s.person][s.drop] -= amount;
      }
    }
  }
  return give.map((g) => Object.fromEntries(Object.entries(g).filter(([, h]) => h > 1e-6)));
}

function tightest(c: Case, crewed: Member[], lanes: string[]): string {
  const cap = capacity(crewed, c.need.length, c.index);
  let worst = 0;
  c.need.forEach((n, s) => { if (n - cap[s] > c.need[worst] - cap[worst] + EPS) worst = s; });
  if (!worst) return "";
  const names = lanes.filter((l, i) => worst >> i & 1 && c.hours[l]).join(" and ");
  const need = Math.round(c.need[worst] * 10) / 10, have = Math.round(cap[worst] * 10) / 10;
  return have
    ? `${names} work needs ${need} hours. The people placed here can give ${have} before the test day.`
    : `${names} work needs ${need} hours, and nobody placed here can do it before the test day.`;
}

export function makePlan(d: Data): Plan {
  const lanes = lanesOf(d), cases = casesOf(d, lanes), placed = place(d, cases, lanes);
  const people: PersonPlan[] = d.people.map((person, i) => ({
    person, at: placed.at[i], travels: !!placed.at[i] && placed.at[i] !== person.home, work: {},
  }));
  const gates = cases.map((c): GatePlan => {
    const here = people.filter((p) => p.at === c.gate.id), crewed = crew(d, lanes, here.map((p) => p.person), c.gate.id);
    const o = outcome(c, crewed);
    shareOut(d, lanes, c.hours, here.map((p) => p.person), c.gate.id, o.days ?? HORIZON).forEach((w, i) => { here[i].work = w; });
    const home = daysNeeded(c.need, crew(d, lanes, d.people.filter((p) => p.home === c.gate.id), c.gate.id));
    const blocked = c.judged.tests.filter((t) => !t.ready).reduce((n, t) => n + t.test.hours, 0);
    const lateDays = Math.max(0, (o.days ?? HORIZON) - c.index);
    const readyDate = o.days === null ? null : dayAfter(d.today, Math.max(c.index, o.days));
    return {
      gate: c.gate, judged: c.judged, mode: o.mode, cost: o.cost, lateDays, readyDate,
      testDate: o.mode === "move" ? readyDate : c.gate.date,
      firstTests: o.first?.tests ?? [], needsVisit: o.first ? c.judged.tests.map((t) => t.test.id).filter((t) => !o.first!.tests.includes(t)) : [],
      hours: c.hours, freeToMove: c.free, noRunner: o.noRunner,
      tight: o.noRunner ? "Nobody placed here is certified to run the tests on the day." : o.mode === "split" || o.mode === "move" ? tightest(c, crewed, lanes) : "",
      decideBy: dayAfter(d.today, Math.max(0, c.index - c.gate.noticeDays)),
      asReported: c.empty ? 0 : c.gate.mobilise + blocked * c.gate.crewRate + (home ?? HORIZON) * c.gate.lateDay,
      asReportedCapped: !c.empty && home === null,
      options: [
        { mode: "work", cost: 0, possible: o.mode === "go" || o.mode === "work", text: "Keep the date and run every test" },
        { mode: "split", cost: o.split ?? 0, possible: o.split !== null, text: "Run part on the day, come back for the rest" },
        { mode: "move", cost: o.move, possible: true, text: "Move the whole test" },
      ],
    };
  });
  const travel = people.filter((p) => p.travels).length * d.rules.travelCost;
  return { gates, people, travel, total: placed.cost, asReported: gates.reduce((n, g) => n + g.asReported, 0) };
}

export interface CertificateValue { person: string; lane: string; saves: number }

/** What the same week would cost with one more certificate. It prices the certificate; it does not say the person is ready. */
export function certificateValues(d: Data): CertificateValue[] {
  const lanes = lanesOf(d), cases = casesOf(d, lanes), base = place(d, cases, lanes).cost;
  const out: CertificateValue[] = [];
  if (base < 1) return out;
  d.people.forEach((p, i) => {
    for (const lane of p.training) {
      if (p.certified.some((c) => c.lane === lane)) continue;
      const people = d.people.map((q, k) => (k === i ? { ...q, certified: [...q.certified, { lane, since: d.today }] } : q));
      const saves = base - place({ ...d, people }, cases, lanes).cost;
      if (saves > 0.5) out.push({ person: p.id, lane, saves });
    }
  });
  return out.sort((a, b) => b.saves - a.saves);
}

export interface CompareValue { gate: string; change: string; saves: number }

const COMPARES_PRICED = 12;

/** The most a missing compare can save: the plan if it shows only the points the change record names. */
export function compareValues(d: Data): CompareValue[] {
  const lanes = lanesOf(d), cases = casesOf(d, lanes), known = new Map<Case, Float64Array>(), base = place(d, cases, lanes, known).cost;
  if (base < 1) return [];
  const voided = (gate: string, change: string) => {
    const j = cases.find((c) => c.gate.id === gate)!.judged;
    return [...j.needed].filter((id) => j.findings.get(id)!.some((f) => f.kind === "changed" && f.group === change)).length;
  };
  const open = d.changes.filter((c) => !c.compare && c.touched.length).map((c) => ({ c, n: voided(c.gate, c.id) })).filter((x) => x.n);
  return open.sort((a, b) => b.n - a.n).slice(0, COMPARES_PRICED).map(({ c }) => {
    const next = { ...d, changes: d.changes.map((x) => (x === c ? { ...x, compare: true } : x)) };
    const [redone] = casesOf({ ...next, gates: d.gates.filter((g) => g.id === c.gate) }, lanes);
    return { gate: c.gate, change: c.id, saves: base - place(next, cases.map((x) => (x.gate.id === c.gate ? redone : x)), lanes, new Map(known)).cost };
  }).filter((v) => v.saves > 0.5).sort((a, b) => b.saves - a.saves);
}
