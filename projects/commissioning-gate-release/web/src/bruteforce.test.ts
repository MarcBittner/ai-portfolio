import { expect, it } from "vitest";
import { judge, workFor } from "./evidence";
import { small } from "./fixture";
import { makePlan } from "./plan";
import type { Data, Gate, Person } from "./types";

/** A second program for the same question: every placement of people, every set of tests, and a flow instead of set sums. */
const HORIZON = 60;
type Need = Record<string, number>;

function flowFits(needs: { lane: string; amount: number; until: 0 | 1 }[], people: { lanes: string[]; cap: [number, number] }[]): boolean {
  // Nodes: 0 source, needs, people in two periods, sink.
  const n = 2 + needs.length + people.length * 2, sink = n - 1;
  const cap = Array.from({ length: n }, () => new Array<number>(n).fill(0));
  needs.forEach((w, i) => {
    cap[0][1 + i] = w.amount;
    people.forEach((p, k) => {
      if (!p.lanes.includes(w.lane)) return;
      for (let t = 0; t <= w.until; t++) cap[1 + i][1 + needs.length + k * 2 + t] = 1e9;
    });
  });
  people.forEach((p, k) => p.cap.forEach((c, t) => { cap[1 + needs.length + k * 2 + t][sink] = c; }));
  let sent = 0;
  for (;;) {
    const from = new Array<number>(n).fill(-1);
    from[0] = 0;
    const queue = [0];
    while (queue.length && from[sink] < 0) {
      const a = queue.shift()!;
      for (let b = 0; b < n; b++) if (from[b] < 0 && cap[a][b] > 1e-9) { from[b] = a; queue.push(b); }
    }
    if (from[sink] < 0) break;
    let amount = Infinity;
    for (let b = sink; b; b = from[b]) amount = Math.min(amount, cap[from[b]][b]);
    for (let b = sink; b; b = from[b]) { cap[from[b]][b] -= amount; cap[b][from[b]] += amount; }
    sent += amount;
  }
  return sent > needs.reduce((s, w) => s + w.amount, 0) - 1e-6;
}

function priceAt(d: Data, gate: Gate, index: number, here: Person[]): number {
  const j = judge(d, gate.id);
  const all = workFor(d, j, j.tests.flatMap((t) => t.gaps)).hours;
  const lanes = new Set(j.tests.flatMap((t) => t.needs).map((n) => d.parts.find((p) => p.gate === gate.id && p.id === j.points.get(n)!.on)!.lane));
  if (!here.some((p) => p.hours > 0 && p.certified.some((c) => lanes.has(c.lane)) && (p.home === gate.id || index >= d.rules.travelDays))) {
    return (HORIZON - index) * gate.lateDay + (index >= gate.noticeDays ? 0 : gate.mobilise + gate.crewRate * j.tests.reduce((s, t) => s + t.test.hours, 0));
  }
  if (!Object.keys(all).length) return 0;
  const crew = (until: number) => here.filter((p) => p.hours > 0).map((p) => {
    const lanes = p.certified.length ? p.certified.map((c) => c.lane)
      : p.training.filter((l) => here.some((q) => q.hours > 0 && q.certified.some((c) => c.lane === l)));
    const rate = p.certified.length ? p.hours : p.hours * d.rules.traineePace;
    const by = (n: number) => rate * Math.max(0, n - (p.home === gate.id ? 0 : d.rules.travelDays));
    const early = by(Math.min(index, until));
    return { lanes, cap: [early, by(until) - early] as [number, number] };
  });
  const finish = (first: Need) => {
    for (let n = 0; n <= HORIZON; n++) {
      const needs = Object.keys(all).flatMap((lane) => {
        const a = first[lane] ?? 0;
        return [{ lane, amount: a, until: 0 as const }, { lane, amount: all[lane] - a, until: 1 as const }];
      });
      if (n >= index || !Object.keys(first).length) if (flowFits(needs, crew(n))) return n;
    }
    return null;
  };
  const late = (n: number | null) => Math.max(0, (n ?? HORIZON) - index) * gate.lateDay;
  const free = index >= gate.noticeDays, hours = j.tests.reduce((s, t) => s + t.test.hours, 0);
  const end = finish({});
  if (end !== null && end <= index) return 0;
  let best = late(end) + (free ? 0 : gate.mobilise + hours * gate.crewRate);
  for (let s = 1; s < 1 << j.tests.length; s++) {
    const inside = j.tests.filter((_, i) => s >> i & 1);
    if (inside.some((t) => t.test.after.some((a) => !inside.some((x) => x.test.id === a)))) continue;
    const first = workFor(d, j, inside.flatMap((t) => t.gaps)).hours;
    const early = Object.keys(first).map((lane) => ({ lane, amount: first[lane], until: 0 as const }));
    if (!flowFits(early, crew(index))) continue;
    const blocked = hours - inside.reduce((x, t) => x + t.test.hours, 0);
    best = Math.min(best, gate.mobilise + (free ? 0 : blocked * gate.crewRate) + late(finish(first)));
  }
  return best;
}

function slowest(d: Data, index: Record<string, number>): number {
  let best = Infinity;
  const at: string[] = [];
  const walk = (i: number) => {
    if (i === d.people.length) {
      const moved = d.people.filter((p, k) => at[k] && at[k] !== p.home).length;
      const cost = d.gates.reduce((s, g) => s + priceAt(d, g, index[g.id], d.people.filter((_, k) => at[k] === g.id)), moved * d.rules.travelCost);
      best = Math.min(best, cost);
      return;
    }
    const p = d.people[i];
    for (const g of p.sendTo ? [p.sendTo] : ["", ...d.gates.map((x) => x.id)]) { at[i] = g; walk(i + 1); }
  };
  walk(0);
  return best;
}

it("matches the slow program on 300 random weeks", () => {
  let seed = 7;
  const rnd = (n: number) => { seed = (seed * 48271) % 2147483647; return seed % n; };
  const seen = new Set<string>();
  const dates = [["2027-01-12", 1], ["2027-01-13", 2], ["2027-01-15", 4], ["2027-01-20", 7]] as const;
  const lanes = ["PLC", "DDC", "OT"];
  for (let run = 0; run < 300; run++) {
    const base = small(), index: Record<string, number> = {};
    const d: Data = { ...base, gates: [], parts: [], points: [], changes: [], tests: [], people: [] };
    for (const id of ["G1", "G2"]) {
      const [date, n] = dates[rnd(4)];
      index[id] = n;
      d.gates.push({ ...base.gates[0], id, date, noticeDays: rnd(5), lateDay: 500 * (1 + rnd(6)), mobilise: 1000 * (1 + rnd(6)) });
      d.parts.push(...base.parts.map((p, i) => ({ ...p, gate: id, lane: i ? lanes[rnd(3)] : p.lane, address: i && !rnd(3) ? "7" : `${id}${i}` })));
      d.points.push(...base.points.map((p) => ({ ...p, gate: id, ...[{}, {}, { result: "" as const }, { result: "fail" as const }, { signedBy: "Tom" }, {}, {}][rnd(7)] })));
      d.tests.push(...base.tests.map((t) => ({ ...t, gate: id, after: rnd(2) ? t.after : [] })));
    }
    for (let i = 0; i < 2 + rnd(3); i++) {
      const some = lanes.filter(() => rnd(2)).map((lane) => ({ lane, since: "" }));
      d.people.push({ id: `P${i}`, home: ["G1", "G2", ""][rnd(3)], hours: rnd(9), certified: some, training: lanes.filter(() => rnd(2)), sendTo: ["", "", "", "G1", "G2"][rnd(5)] });
    }
    d.people.push({ ...base.people[0], home: "", hours: 0 });
    const plan = makePlan(d);
    plan.gates.forEach((g) => seen.add(g.mode));
    expect(plan.total, `week ${run}`).toBeCloseTo(slowest(d, index), 4);
    for (const g of plan.gates) {
      if (g.readyDate === null) continue;
      const given: Need = {};
      plan.people.filter((p) => p.at === g.gate.id).forEach((p) => Object.entries(p.work).forEach(([l, h]) => { given[l] = (given[l] ?? 0) + h; }));
      for (const [lane, h] of Object.entries(g.hours)) expect(given[lane] ?? 0, `week ${run} ${lane}`).toBeCloseTo(h, 4);
    }
  }
  expect([...seen].sort()).toEqual(["go", "move", "split", "work"]);
}, 120_000);
