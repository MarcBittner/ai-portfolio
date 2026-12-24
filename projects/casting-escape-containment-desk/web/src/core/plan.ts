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
  const free = new Map(parts.map((p) => [p, a.blades.filter((b) => b.status === "free" && b.part === p).length]));
  const held = new Map(parts.map((p) => [p, clearable(a, ix, p).length]));
  let best = { orders: [] as Order[], extra: new Map<string, number>(), saved: 0, used: 0 };
  for (let mask = 1; mask < 1 << orders.length; mask++) {
    const set = orders.filter((_, i) => mask & (1 << i));
    const saved = set.reduce((n, o) => n + o.late_cost, 0);
    if (saved < best.saved) continue;
    const extra = new Map<string, number>();
    let used = 0;
    let fits = true;
    for (const p of parts) {
      const short = Math.max(0, set.reduce((n, o) => n + (o.part === p ? o.qty : 0), 0) - free.get(p)!);
      if (short > held.get(p)!) fits = false;
      extra.set(p, short);
      used += short;
    }
    if (!fits || used > spare) continue;
    if (saved > best.saved || used < best.used || best.orders.length === 0) best = { orders: set, extra, saved, used };
  }
  return best;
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
  if (!st) return `${station} has no detection study for this defect.`;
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
    const close = (goals: Target[]): Set<string> | null => {
      const chosen = new Set<string>();
      for (const g of goals) {
        const queue = g.blades.filter((b) => !chosen.has(b.serial));
        while (!g.closed({ ...ix, assumed: chosen })) {
          const next = queue.shift();
          if (!next || chosen.size >= maxBlades) return null;
          chosen.add(next.serial);
        }
      }
      return chosen;
    };
    // A goal the hours cannot reach alone cannot be reached together with others either.
    const goals = targets(ix, findCauses(ix)).filter((g) => close([g]) !== null);
    for (let mask = 1; mask < 1 << goals.length; mask++) {
      const wanted = goals.filter((_, i) => mask & (1 << i));
      const chosen = close(wanted);
      if (!chosen) continue;
      const choice = finish(ix, orders, [...chosen], wanted.map((g) => g.label), maxBlades);
      if (better(choice, best) < 0) best = choice;
    }
  }
  return { ...best, refused, oneByOne };
}

