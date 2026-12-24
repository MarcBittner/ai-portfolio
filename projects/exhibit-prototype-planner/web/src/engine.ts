import { Calendar } from "./calendar";
import { type Call, CALLS, type Day, type Part, type Person, type Project, type Route, type Unknown } from "./types";

export interface LastDays {
  drawn: Day;
  /** Only for a part whose question is open. */
  fallback?: Day;
  /** The last morning on which either route can still start and open on time. */
  bothOpen: Day;
}

export interface TestSlot {
  part: string;
  person: string;
  start: Day;
  end: Day;
}

export interface Option {
  /** Expected cost of the whole project with this call, lost ideas included. Infinity when it cannot be done. */
  total: number;
  /** What the other parts do in the best plan that contains this call. */
  calls: Map<string, Call>;
  onTime: number;
  worstSlip: number;
  blocked?: "skill" | "late";
  /** When blocked as late: the morning after the test could end at best. */
  earliest?: Day;
}

export interface Outlook {
  total: number;
  cash: number;
  lostIdeas: number;
  onTime: number;
  worstSlip: number;
  worstCash: number;
}

export interface Hire {
  person: string;
  saving: number;
  tests: string[];
}

export interface Plan extends Outlook {
  calls: Map<string, Call>;
  tests: TestSlot[];
  options: Map<string, Record<Call, Option>>;
  last: Map<string, LastDays>;
  /** The same project with every open idea built as drawn and nothing tested. */
  untested: Outlook;
  hires: Hire[];
  brokenLocks: string[];
}

type OpenPart = Part & { unknown: Unknown };
const isOpen = (part: Part): part is OpenPart => !!part.unknown && !part.settled;

export const openParts = (p: Project) => p.parts.filter(isOpen);
export const settledRoute = (part: Part): Route =>
  part.settled === "fails" && part.unknown ? part.unknown.fallback : part.drawn;

export function calendarFor(p: Project): Calendar {
  const length = (r: Route) => r.lead + r.work * 2 + 7;
  let span = 60 + p.holidays.length * 2;
  for (const part of p.parts) {
    span += length(part.drawn) + (part.unknown ? length(part.unknown.fallback) + part.unknown.testDays * 2 + part.unknown.testLead : 0);
  }
  const days = [p.today, p.opening, ...p.parts.map((x) => x.notBefore ?? p.today), ...p.people.map((x) => x.from)];
  return new Calendar(Math.min(...days) - span, Math.max(...days) + span, p.holidays);
}

/** Parts in an order where everything a part needs comes before it. Null when they need each other in a circle. */
export function inOrder(parts: Part[]): Part[] | null {
  const placed = new Set<string>();
  const out: Part[] = [];
  while (out.length < parts.length) {
    const ready = parts.filter((x) => !placed.has(x.name) && x.needs.every((n) => placed.has(n)));
    if (!ready.length) return null;
    for (const x of ready) {
      placed.add(x.name);
      out.push(x);
    }
  }
  return out;
}

function lastStart(cal: Calendar, end: Day, r: Route): Day {
  return cal.previous(cal.begin(end, r.work) - r.lead);
}

/** Counts back from the opening. A later part that is still undecided is given its longer route. */
export function lastDays(p: Project, cal = calendarFor(p)): Map<string, LastDays> {
  const out = new Map<string, LastDays>();
  for (const part of inOrder(p.parts)!.reverse()) {
    const end = Math.min(p.opening, ...p.parts.filter((x) => x.needs.includes(part.name)).map((x) => out.get(x.name)!.bothOpen));
    const drawn = lastStart(cal, end, settledRoute(part));
    if (isOpen(part)) {
      const fallback = lastStart(cal, end, part.unknown.fallback);
      out.set(part.name, { drawn, fallback, bothOpen: Math.min(drawn, fallback) });
    } else out.set(part.name, { drawn, bothOpen: drawn });
  }
  return out;
}

export interface CountStep {
  part: string;
  route: Route;
  start: Day;
  end: Day;
}

/** The parts that set a part's last day, from that part to the opening. */
export function countBack(p: Project, name: string): CountStep[] {
  const cal = calendarFor(p);
  const last = lastDays(p, cal);
  const steps: CountStep[] = [];
  let part = p.parts.find((x) => x.name === name);
  while (part) {
    const { bothOpen, drawn } = last.get(part.name)!;
    const route = drawn === bothOpen || !part.unknown ? settledRoute(part) : part.unknown.fallback;
    const later: Part[] = p.parts.filter((x) => x.needs.includes(part!.name));
    const next = later.sort((a, b) => last.get(a.name)!.bothOpen - last.get(b.name)!.bothOpen)[0];
    const end = Math.min(p.opening, next ? last.get(next.name)!.bothOpen : p.opening);
    steps.push({ part: part.name, route, start: bothOpen, end });
    part = next;
  }
  return steps;
}

interface Slip {
  expected: number;
  onTime: number;
  worst: number;
}

/** Runs the project forward from today for every way the untested ideas can turn out. */
function slipCalculator(p: Project, cal: Calendar, last: Map<string, LastDays>, open: OpenPart[]) {
  const parts = inOrder(p.parts)!;
  const at = new Map(parts.map((x, i) => [x.name, i]));
  const needs = parts.map((x) => x.needs.map((n) => at.get(n)!));
  const which = parts.map((x) => open.findIndex((o) => o.name === x.name));
  const end = new Array<Day>(parts.length).fill(0);
  const run = (start: Day, r: Route) => {
    const held = cal.next(start) + r.lead;
    return cal.finish(held, r.work);
  };
  const lateness = (calls: Call[], failed: number) => {
    let latest = p.today;
    parts.forEach((part, i) => {
      let start = Math.max(p.today, part.notBefore ?? p.today);
      for (const n of needs[i]) start = Math.max(start, end[n]);
      const o = which[i];
      if (o < 0) end[i] = run(start, settledRoute(part));
      else {
        const back = open[o].unknown.fallback;
        const call = calls[o];
        if (call === "fallback") end[i] = run(start, back);
        else if (call === "build") {
          end[i] = run(start, part.drawn);
          if ((failed >> o) & 1) end[i] = run(end[i], back);
        } else {
          // A tested part may wait for its answer until the last day both routes are open.
          if (call === "test") start = Math.max(start, last.get(part.name)!.bothOpen);
          end[i] = Math.max(run(start, part.drawn), run(start, back));
        }
      }
      latest = Math.max(latest, end[i]);
    });
    return Math.max(0, latest - p.opening);
  };
  const memo = new Map<number, Slip>();
  return (code: number, calls: Call[]): Slip => {
    const known = memo.get(code);
    if (known) return known;
    const blind = open.map((_, i) => i).filter((i) => calls[i] === "build");
    const slip: Slip = { expected: 0, onTime: 0, worst: 0 };
    for (let f = 0; f < 1 << blind.length; f++) {
      let chance = 1;
      let failed = 0;
      blind.forEach((o, bit) => {
        const odds = open[o].unknown.odds / 100;
        if ((f >> bit) & 1) failed |= 1 << o;
        chance *= (f >> bit) & 1 ? 1 - odds : odds;
      });
      if (!chance) continue;
      const late = lateness(calls, failed);
      slip.expected += chance * late;
      if (!late) slip.onTime += chance;
      slip.worst = Math.max(slip.worst, late);
    }
    memo.set(code, slip);
    return slip;
  };
}

interface Roster {
  cost: number[];
  slots: (tested: number) => TestSlot[];
}

/**
 * The cheapest way to staff every set of tests. For one person the earliest finish of a set is all that matters for
 * what comes next, so each set is solved once from its smaller sets; people are then combined over disjoint sets.
 */
function staffTests(p: Project, cal: Calendar, last: Map<string, LastDays>, open: OpenPart[], people: Person[]): Roster {
  const size = 1 << open.length;
  const release = open.map((o) => cal.next(p.today + o.unknown.testLead));
  const solo = people.map((who) => {
    const done = new Array<Day>(size).fill(Infinity);
    const final = new Array<number>(size).fill(-1);
    const cost = new Array<number>(size).fill(Infinity);
    done[0] = Math.max(p.today, who.from);
    cost[0] = 0;
    for (let set = 1; set < size; set++) {
      open.forEach((o, i) => {
        const before = set & ~(1 << i);
        if (before === set || done[before] === Infinity || !who.skills.includes(o.unknown.skill)) return;
        const end = cal.finish(cal.next(Math.max(done[before], release[i])), o.unknown.testDays);
        const due = last.get(o.name)!.bothOpen;
        if (end > due || end > who.until + 1) return;
        const later = final[set] >= 0 && due > last.get(open[final[set]].name)!.bothOpen;
        if (end < done[set] || (end === done[set] && later)) {
          done[set] = end;
          final[set] = i;
          cost[set] = cost[before] + o.unknown.testDays * who.rate + o.unknown.testCost;
        }
      });
    }
    return { who, done, final, cost };
  });

  let cost = new Array<number>(size).fill(Infinity);
  cost[0] = 0;
  const shares: number[][] = [];
  for (const one of solo) {
    const next = cost.slice();
    const share = new Array<number>(size).fill(0);
    for (let set = 1; set < size; set++) {
      for (let mine = set; mine; mine = (mine - 1) & set) {
        const sum = one.cost[mine] + cost[set & ~mine];
        if (sum < next[set]) {
          next[set] = sum;
          share[set] = mine;
        }
      }
    }
    cost = next;
    shares.push(share);
  }

  const slots = (tested: number) => {
    const out: TestSlot[] = [];
    for (let i = solo.length - 1; i >= 0; i--) {
      let mine = shares[i][tested];
      tested &= ~mine;
      while (mine) {
        const o = solo[i].final[mine];
        const end = solo[i].done[mine];
        out.push({ part: open[o].name, person: solo[i].who.name, start: cal.begin(end, open[o].unknown.testDays), end });
        mine &= ~(1 << o);
      }
    }
    return out.sort((a, b) => a.start - b.start || a.end - b.end);
  };
  return { cost, slots };
}

/** Compares every combination of calls; `staffTests` and the slip memo make each one a table lookup. */
export function solve(p: Project): Plan {
  const cal = calendarFor(p);
  const last = lastDays(p, cal);
  const open = openParts(p);
  const slipOf = slipCalculator(p, cal, last, open);
  const combos = 4 ** open.length;
  const decode = (code: number) => open.map((_, i) => CALLS[(code >> (2 * i)) & 3]);

  const settled = p.parts.filter((x) => !isOpen(x));
  const fixedCash =
    settled.reduce((sum, x) => sum + settledRoute(x).cost, 0) + p.parts.reduce((sum, x) => sum + (x.spent ?? 0), 0);
  const fixedLoss = settled.reduce((sum, x) => sum + (x.settled === "fails" ? x.unknown!.ideaValue : 0), 0);

  const money = open.map((o) => {
    const good = o.unknown.odds / 100;
    const [a, b, idea] = [o.drawn.cost, o.unknown.fallback.cost, o.unknown.ideaValue];
    return {
      test: { cash: good * a + (1 - good) * b, loss: (1 - good) * idea, worst: Math.max(a, b) },
      build: { cash: a + (1 - good) * b, loss: (1 - good) * idea, worst: a + b },
      both: { cash: a + b, loss: (1 - good) * idea, worst: a + b },
      fallback: { cash: b, loss: idea, worst: b },
    };
  });
  const testedIn = (calls: Call[]) => calls.reduce((set, c, i) => (c === "test" ? set | (1 << i) : set), 0);

  const outlook = (code: number, roster: Roster): Outlook => {
    const calls = decode(code);
    const slip = slipOf(code, calls);
    const tests = roster.cost[testedIn(calls)];
    const sum = (key: "cash" | "loss" | "worst") => calls.reduce((s, c, i) => s + money[i][c][key], 0);
    const cash = fixedCash + tests + sum("cash") + slip.expected * p.slipPerDay;
    const lostIdeas = fixedLoss + sum("loss");
    return {
      cash,
      lostIdeas,
      total: cash + lostIdeas,
      onTime: slip.onTime,
      worstSlip: slip.worst,
      worstCash: fixedCash + tests + sum("worst") + slip.worst * p.slipPerDay,
    };
  };

  /** Best plan, and for every part the best plan with each call forced on it while the other locks hold. */
  const search = (roster: Roster, locks: (Call | undefined)[]) => {
    let best = { total: Infinity, code: 0 };
    const forced = open.map(() => CALLS.map(() => ({ total: Infinity, code: 0 })));
    for (let code = 0; code < combos; code++) {
      const calls = decode(code);
      let broken = -1;
      let count = 0;
      calls.forEach((c, i) => {
        if (locks[i] && locks[i] !== c) {
          broken = i;
          count++;
        }
      });
      if (count > 1) continue;
      let total = fixedCash + fixedLoss + roster.cost[testedIn(calls)];
      calls.forEach((c, i) => (total += money[i][c].cash + money[i][c].loss));
      const targets = calls.map((_, i) => i).filter((i) => !count || i === broken);
      // Being late only adds cost, so a combination that is already beaten needs no run through the calendar.
      if (targets.every((i) => total >= forced[i][(code >> (2 * i)) & 3].total) && (count || total >= best.total)) continue;
      total += slipOf(code, calls).expected * p.slipPerDay;
      if (!count && total < best.total) best = { total, code };
      for (const i of targets) {
        const slot = forced[i][(code >> (2 * i)) & 3];
        if (total < slot.total) Object.assign(slot, { total, code });
      }
    }
    return { best, forced };
  };

  const onProject = p.people.filter((x) => x.onProject);
  const roster = staffTests(p, cal, last, open, onProject);
  let locks = open.map((o) => o.lock);
  let found = search(roster, locks);
  let brokenLocks: string[] = [];
  if (found.best.total === Infinity) {
    brokenLocks = open.filter((o) => o.lock === "test").map((o) => o.name);
    locks = locks.map((l) => (l === "test" ? undefined : l));
    found = search(roster, locks);
  }

  const named = (code: number) => new Map(decode(code).map((c, i) => [open[i].name, c]));
  const options = new Map<string, Record<Call, Option>>();
  open.forEach((o, i) => {
    const row = Object.fromEntries(
      CALLS.map((c, k) => {
        const { total, code } = found.forced[i][k];
        const { onTime, worst } = slipOf(code, decode(code));
        return [c, { total, calls: named(code), onTime, worstSlip: worst }];
      }),
    ) as Record<Call, Option>;
    if (roster.cost[1 << i] === Infinity) {
      const able = onProject.filter((x) => x.skills.includes(o.unknown.skill));
      row.test.blocked = able.length ? "late" : "skill";
      if (able.length) {
        const from = (x: Person) => cal.next(Math.max(p.today + o.unknown.testLead, x.from));
        row.test.earliest = Math.min(...able.map((x) => cal.finish(from(x), o.unknown.testDays)));
      }
    }
    options.set(o.name, row);
  });

  const hires = p.people
    .filter((x) => !x.onProject)
    .map((extra) => {
      const more = staffTests(p, cal, last, open, [...onProject, extra]);
      const { best } = search(more, locks);
      const tests = more.slots(testedIn(decode(best.code))).filter((t) => t.person === extra.name);
      return { person: extra.name, saving: Math.max(0, found.best.total - best.total), tests: tests.map((t) => t.part) };
    });

  const buildAll = open.reduce((code, _, i) => code | (CALLS.indexOf("build") << (2 * i)), 0);
  return {
    ...outlook(found.best.code, roster),
    calls: named(found.best.code),
    tests: roster.slots(testedIn(decode(found.best.code))),
    options,
    last,
    untested: outlook(buildAll, roster),
    hires,
    brokenLocks,
  };
}
