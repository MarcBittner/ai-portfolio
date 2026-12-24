import { expect, it } from "vitest";
import { addWorkdays } from "./dates";
import { schedule, solve } from "./engine";
import type { Piece, Plan, Way } from "./types";

// A second, slow answer to the same question that shares no code with the engine:
// every mix of ways, every order of work, walked in tenths of a working day.
const FROM = "2027-01-04";
let seed = 7;
const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;

interface Job { piece: number; days: number; due: number; payback: boolean }

function slow(plan: Plan, dueDay: (id: string) => number, H: number): number | null {
  const { pieces, promises } = plan;
  const users = pieces.map(() => [] as { day: number; strict: boolean }[]);
  const use = (id: string, d: number, strict: boolean) => {
    const i = pieces.findIndex((p) => p.id === id);
    users[i].push({ day: d, strict });
    for (const b of pieces[i].after) use(b, d, false);
  };
  for (const p of promises) for (const n of p.needs) use(n.piece, dueDay(p.id), !!n.strict);
  const wanted = pieces.map((_, i) => i).filter((i) => users[i].length);
  let bestCost: number | null = null;

  const tryMix = (mix: Way[]) => {
    const jobs: Job[] = [];
    const perDay = new Array(H).fill(plan.buildDays / 5);
    let cost = 0;
    for (const [k, i] of wanted.entries()) {
      const w = mix[k];
      const first = Math.min(...users[i].map((u) => u.day));
      const strict = Math.min(H, ...users[i].filter((u) => u.strict).map((u) => u.day));
      const mustBeProper = users[i].some((u) => u.strict);
      if (w.kind !== "proper" && mustBeProper && strict <= first) return;
      jobs.push({ piece: i, days: w.days, due: first, payback: false });
      cost += w.days;
      const end = w.kind === "proper" ? H : strict;
      const seen = new Set<string>();
      const customers = promises.filter((p) => {
        const reach = (id: string): boolean => id === pieces[i].id || pieces.find((x) => x.id === id)!.after.some(reach);
        return p.needs.some((n) => reach(n.piece)) && !seen.has(p.id) && seen.add(p.id);
      }).map((p) => dueDay(p.id));
      for (const c of customers) for (let d = c; d < end; d++) { perDay[d] -= w.load / 5; cost += w.load / 5; }
      if (w.kind !== "proper") {
        const none = w.undo + w.undoPer === 0;
        const back = none ? (mustBeProper ? pieces[i].ways[0].days : 0)
          : w.undo + w.undoPer * customers.filter((c) => c < end || (end === H && c <= H)).length;
        if (back > 0) jobs.push({ piece: i, days: back, due: end, payback: true });
        cost += back;
      }
    }
    if (perDay.some((x) => x < -1e-9)) return;
    const order = (left: Job[], doneAt: number, built: Set<number>): boolean => {
      if (!left.length) return true;
      return left.some((j, n) => {
        if (j.payback ? !built.has(j.piece) : pieces[j.piece].after.some((b) => !built.has(pieces.findIndex((p) => p.id === b)))) return false;
        const at = doneAt + j.days;
        let room = 0;
        for (let d = 0; d < j.due; d++) room += perDay[d];
        if (at > room + 1e-9) return false;
        return order(left.filter((_, m) => m !== n), at, j.payback ? built : new Set([...built, j.piece]));
      });
    };
    if ((bestCost === null || cost < bestCost - 1e-9) && order(jobs, 0, new Set())) bestCost = cost;
  };
  const mixes = (k: number, mix: Way[]): void => {
    if (k === wanted.length) return tryMix(mix);
    for (const w of pieces[wanted[k]].ways) if (!w.oneWay) mixes(k + 1, [...mix, w]);
  };
  mixes(0, []);
  return bestCost;
}

it("agrees with trying every mix and every order on 600 random plans", () => {
  let feasible = 0;
  for (let round = 0; round < 600; round++) {
    const H = 12 + rnd(8);
    const pieces: Piece[] = Array.from({ length: 2 + rnd(3) }, (_, i) => ({
      id: `p${i}`, name: `p${i}`, words: [], after: i && rnd(3) === 0 ? [`p${rnd(i)}`] : [],
      ways: [
        { id: "full", kind: "proper" as const, label: "", days: 1 + rnd(6), load: 0, undo: 0, undoPer: 0 },
        { id: "fast", kind: "quick" as const, label: "", days: rnd(3), load: rnd(3) / 2, undo: rnd(4), undoPer: rnd(2),
          ...(rnd(9) === 0 ? { oneWay: "x" } : {}) },
        ...(rnd(2) ? [{ id: "hand", kind: "hand" as const, label: "", days: 0, load: 1 + rnd(3), undo: rnd(5), undoPer: 0 }] : []),
      ],
    }));
    const days: Record<string, number> = {};
    const promises = Array.from({ length: 1 + rnd(3) }, (_, i) => {
      days[`c${i}`] = 2 + rnd(H - 2);
      const mine = pieces.filter(() => rnd(2));
      return {
        id: `c${i}`, customer: `c${i}`, date: addWorkdays(FROM, days[`c${i}`]), worth: 1, signed: false,
        needs: (mine.length ? mine : [pieces[0]]).map((p) => ({ piece: p.id, strict: rnd(5) === 0 })),
      };
    });
    const plan: Plan = { from: FROM, until: addWorkdays(FROM, H), buildDays: 3 + rnd(3), support: 0, pieces, promises };
    const want = slow(plan, (id) => days[id], H);
    const got = solve(plan);
    expect(got === null, `round ${round}`).toBe(want === null);
    if (got && want !== null) {
      feasible++;
      expect(got.cost, `round ${round}`).toBeCloseTo(want, 6);
      for (const b of schedule(plan, got)) expect(b.finish, `round ${round}`).toBeLessThanOrEqual(b.due + 1e-6);
    }
  }
  expect(feasible).toBeGreaterThan(150);
  expect(feasible).toBeLessThan(550);
});
