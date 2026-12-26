import { expect, it } from "vitest";
import { arrival, fits, installDays, offset, roomReady, solve } from "../src/engine";
import { RULES } from "../src/sample";
import type { Kind, Kit, Program, Venue } from "../src/types";

// A slow, plain enumeration that shares only the date rules with the solver. It tries every hand-out of kits,
// every freight choice, every crew order and every choice of nights, with no pruning.
function brute(p: Program): number {
  const r = p.rules;
  const limit = p.limit ?? Infinity;
  let best = Infinity;
  const slots = p.venues.flatMap((v, i) => v.needs.map((kind) => ({ i, kind })));
  const start = p.venues.map((v) => Math.max(p.today, roomReady(v, r)));
  const crewUp = (cost: number, from: number[]) => {
    const go = (left: number[], free: number[], hired: boolean[], spent: number, loss: number) => {
      if (!left.length) { if (spent <= limit) best = Math.min(best, spent + loss); return; }
      for (const i of left) for (let c = 0; c < p.crews.length; c++) for (const night of [0, 1]) {
        const v = p.venues[i];
        const s = Math.max(from[i], free[c]);
        const done = s + installDays(v, r) - night * r.shiftSaves;
        const open = Math.max(done, v.manuals);
        if (v.hold && open > v.target) continue;
        go(left.filter((x) => x !== i), free.map((f, x) => (x === c ? done + r.travelDays : f)), hired.map((h, x) => h || x === c),
          spent + night * r.shiftCost + (p.crews[c].id === v.crew ? 0 : r.rebookCost) + (hired[c] ? 0 : p.crews[c].fee),
          loss + (open > v.target ? v.missLoss + (open - v.target) * v.dayLoss : 0));
      }
    };
    go(p.venues.map((_, i) => i), p.crews.map((c) => Math.max(c.free, p.today)), p.crews.map((c) => !c.fee), cost, 0);
  };
  const deal = (n: number, used: string[], from: number[], cost: number) => {
    if (n === slots.length) return crewUp(cost, from);
    const { i, kind } = slots[n];
    for (const k of p.kits) {
      if (k.kind !== kind || used.includes(k.id) || !fits(k, p.venues[i])) continue;
      const moved = k.venue !== p.venues[i].id;
      for (const air of k.state === "factory" ? [false, true] : [false]) {
        const at = arrival(k, p, air, moved) - offset(p.venues[i], kind, r);
        deal(n + 1, [...used, k.id], from.map((d, x) => (x === i ? Math.max(d, at) : d)),
          cost + (moved ? r.moveCost : 0) + (air ? r.airCost[kind] : 0));
      }
    }
  };
  deal(0, [], start, 0);
  return best;
}

it("finds the same cheapest total as plain enumeration on 300 random programs", () => {
  let seed = 341;
  const rnd = (n: number) => { seed = (seed * 48271) % 2147483647; return seed % n; };
  let changed = 0;
  let impossible = 0;
  for (let run = 0; run < 300; run++) {
    const venues: Venue[] = [0, 1, 2].map((i) => ({
      id: `V${i}`, name: `V${i}`, pilot: false, film: "F", target: 25 + rnd(40), power: rnd(4) ? "208" : "380", seats: 80 + rnd(40), screen: 0,
      needs: (rnd(3) ? ["seats"] : ["seats", "effects"]) as Kind[], room: rnd(25), impact: -40, singleLine: rnd(8) - 21, network: -10, manuals: rnd(50),
      missLoss: 20_000 + rnd(300) * 1000, dayLoss: 1000 + rnd(9000), crew: rnd(2) ? "A" : "B", visit: i + 1, shift: false, hold: rnd(5) === 0,
    }));
    const kits: Kit[] = venues.flatMap((v) => v.needs.map((kind): Kit => ({
      id: `${kind}-${v.id}`, kind, power: v.power, size: v.seats + rnd(30), venue: v.id,
      state: rnd(2) ? "factory" : "stock", date: rnd(35), air: false, added: 0,
    })));
    const p: Program = {
      today: 0, venues, kits, crews: [{ id: "A", free: rnd(10), fee: 0 }, { id: "B", free: rnd(20), fee: 0 }, { id: "H", free: rnd(20), fee: 40_000 + rnd(60) * 1000 }],
      rules: structuredClone(RULES), levers: { move: true, air: true, crews: true, shift: true, hire: true },
      limit: rnd(3) ? null : rnd(120) * 1000, committed: 0,
    };
    const s = solve(p);
    expect(s?.total ?? Infinity, `run ${run}`).toBe(brute(p));
    if (!s) impossible++;
    else if (s.actions.length) changed++;
    if (s) expect(s.proven).toBe(true);
  }
  expect(changed).toBeGreaterThan(100);
  expect(impossible).toBeGreaterThan(10);
});
