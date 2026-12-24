import {
  batchCleared, buildIndex, evidence, findCauses, furnaceWindow, judge, membersOf, REQUIRED_POD,
  type Analysis, type Cause, type Index,
} from "./engine";
import type { Blade, Dataset, Order, Settings } from "./types";

export const MAX_ORDERS = 12;
/** Each target doubles the number of plans compared. */
const MAX_TARGETS = 6;

export interface Choice {
  blades: string[];
  /** What the first blades are for, in plain words. */
  rulesOut: string[];
  orders: string[];
  lateCost: number;
  holdAfter: number;
  notifyAfter: number;
}

export interface Plan extends Choice {
  refused: string | null;
  oneByOne: Choice;
}

interface Target {
  label: string;
  blades: Blade[];
  closed: (ix: Index) => boolean;
}

function targets(ix: Index, causes: Cause[]): Target[] {
  const usable = (step: Cause["step"]) => (b: Blade) =>
    b.location === "in_house" && !ix.defect.has(b.serial) && !ix.rejectedElse.has(b.serial) && evidence(ix, b.serial, step).pod === 0;
  const out: Target[] = [];
  for (const c of causes.filter((x) => !x.cleared && !x.byHand)) {
    const members = membersOf(ix, c.step, c.value);
    const free = members.filter(usable(c.step));
    if (c.step !== "furnace") {
      if (c.needed === null) continue;
      out.push({
        label: `rule out ${c.value}`, blades: free.sort((a, b) => a.serial.localeCompare(b.serial)),
        closed: (x) => batchCleared(x, members, c.step),
      });
      continue;
    }
    const badRuns = members.filter((b) => ix.defect.has(b.serial)).map((b) => b.run);
    const runs = members.map((b) => b.run);
    const last = Math.max(...badRuns);
    const first = Math.min(...badRuns);
    const end = Math.max(...runs);
    const start = Math.min(...runs);
    if (last < end && c.runs.includes(end)) {
      out.push({
        label: `show when the ${c.value} drift ended`,
        blades: free.filter((b) => b.run >= last).sort((a, b) => a.run - b.run || a.serial.localeCompare(b.serial)),
        closed: (x) => !furnaceWindow(x, members).runs.includes(end),
      });
    }
    if (first > start && c.runs.includes(start)) {
      out.push({
        label: `show when the ${c.value} drift began`,
        blades: free.filter((b) => b.run <= first).sort((a, b) => b.run - a.run || a.serial.localeCompare(b.serial)),
        closed: (x) => !furnaceWindow(x, members).runs.includes(start),
      });
    }
  }
  return out.slice(0, MAX_TARGETS);
}

const clearable = (a: Analysis, ix: Index, part?: string) =>
  a.blades.filter((b) => b.status === "hold" && !ix.rejectedElse.has(b.serial) && (!part || b.part === part));

/** Best set of whole orders when `spare` more held blades can be cleared one at a time. */
function pickOrders(a: Analysis, ix: Index, orders: Order[], spare: number): { orders: Order[]; extra: Map<string, number> } {
  const parts = [...new Set(orders.map((o) => o.part))];
  const partOf = orders.map((o) => parts.indexOf(o.part));
  const free = parts.map((p) => a.blades.filter((b) => b.status === "free" && b.part === p).length);
  const held = parts.map((p) => clearable(a, ix, p).length);
  const need = parts.map(() => 0);
  let best = { mask: 0, saved: 0, used: 0 };
  for (let mask = 1; mask < 1 << orders.length; mask++) {
    need.fill(0);
    let saved = 0;
    for (let i = 0; i < orders.length; i++) {
      if (!(mask & (1 << i))) continue;
      saved += orders[i].late_cost;
      need[partOf[i]] += orders[i].qty;
    }
    if (saved < best.saved) continue;
    let used = 0;
    let fits = true;
    for (let p = 0; p < parts.length; p++) {
      const short = Math.max(0, need[p] - free[p]);
      if (short > held[p]) fits = false;
      used += short;
    }
    if (!fits || used > spare) continue;
    if (saved > best.saved || used < best.used || best.mask === 0) best = { mask, saved, used };
  }
  const picked = orders.filter((_, i) => best.mask & (1 << i));
  const short = (p: string, i: number) => Math.max(0, picked.reduce((n, o) => n + (o.part === p ? o.qty : 0), 0) - free[i]);
  return { orders: picked, extra: new Map(picked.length ? parts.map((p, i) => [p, short(p, i)]) : []) };
}

function finish(ix: Index, orders: Order[], first: string[], rulesOut: string[], maxBlades: number): Choice {
  const withFirst = { ...ix, assumed: new Set(first) };
  const a = judge(withFirst);
  const pick = pickOrders(a, ix, orders, maxBlades - first.length);
  const extra = [...pick.extra].flatMap(([part, n]) => clearable(a, ix, part).slice(0, n).map((b) => b.serial));
  const blades = [...first, ...extra];
  const after = extra.length ? judge({ ...ix, assumed: new Set(blades) }) : a;
  return {
    blades, rulesOut, orders: pick.orders.map((o) => o.id),
    lateCost: orders.filter((o) => !pick.orders.includes(o)).reduce((n, o) => n + o.late_cost, 0),
    holdAfter: after.blades.filter((b) => b.status === "hold").length,
    notifyAfter: after.blades.filter((b) => b.status === "notify").length,
  };
}

const better = (a: Choice, b: Choice) =>
  a.lateCost - b.lateCost || a.notifyAfter - b.notifyAfter || a.blades.length - b.blades.length;

export function stationProblem(ix: Index, station: string): string | null {
  const st = ix.bound.get(station);
  if (!st) return `${station ? `${station} has no` : "No station has a"} detection study for this defect.`;
  if (!st.inService) return `${station} failed its last check or has none. Log a passed check before using it.`;
  if (!st.qualified) {
    return `${station} has shown ${(st.bound * 100).toFixed(1)}% detection. It needs ${REQUIRED_POD * 100}% before it can clear a blade.`;
  }
  return null;
}

export function makePlan(ds: Dataset, set: Settings, hours: number): Plan {
  const ix = buildIndex(ds, set);
  const orders = ds.orders.filter((o) => !o.released);
  const refused = stationProblem(ix, set.station);
  const maxBlades = refused ? 0 : Math.floor(hours / set.hoursPerBlade + 1e-9);
  const oneByOne = finish(ix, orders, [], [], maxBlades);
  let best = oneByOne;
  if (maxBlades > 0) {
    /** Blades that reach one more goal after those already chosen. */
    const reach = (before: string[], g: Target): string[] | null => {
      const taken = new Set(before);
      const queue = g.blades.map((b) => b.serial).filter((s) => !taken.has(s));
      const enough = (n: number) => g.closed({ ...ix, assumed: new Set([...before, ...queue.slice(0, n)]) });
      // Another clean blade never reopens a cause, so the smallest number that is enough can be bisected.
      let lo = 0;
      let hi = Math.min(queue.length, maxBlades - before.length);
      if (!enough(hi)) return null;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (enough(mid)) hi = mid;
        else lo = mid + 1;
      }
      return [...before, ...queue.slice(0, hi)];
    };
    // A goal the hours cannot reach alone cannot be reached together with others either.
    const goals = targets(ix, findCauses(ix)).filter((g) => reach([], g) !== null);
    const chosen: (string[] | null)[] = [[]];
    for (let mask = 1; mask < 1 << goals.length; mask++) {
      const last = 31 - Math.clz32(mask);
      const before = chosen[mask ^ (1 << last)];
      const blades = before && reach(before, goals[last]);
      chosen.push(blades);
      if (!blades) continue;
      const wanted = goals.filter((_, i) => mask & (1 << i));
      const choice = finish(ix, orders, blades, wanted.map((g) => g.label), maxBlades);
      if (better(choice, best) < 0) best = choice;
    }
  }
  return { ...best, refused, oneByOne };
}

