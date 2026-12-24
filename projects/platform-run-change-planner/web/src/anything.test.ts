import { expect, it } from "vitest";
import { START } from "./defaults";
import { capacity, evaluate, instead, WEEKS, type Data, type Settings } from "./engine";
import { advice, note, reason, trade } from "./words";

/** A small generator with a fixed start, so that a failure can be repeated. */
function dice(seed: number) {
  let x = seed + 1;
  return (n: number) => { x = (x * 48271) % 2147483647; return x % n; };
}

it("keeps its promises for 150 made-up teams", () => {
  for (let seed = 0; seed < 150; seed++) {
    const d = dice(seed * 7919);
    const skills = ["A", "B", "C"].slice(0, 1 + d(3));
    const people: Data["people"] = Array.from({ length: 1 + d(6) }, (_, i) => ({ name: `p${i}`, skill: skills[i % skills.length], hours: 8 + d(33), kind: d(3) ? "employee" : "contractor", rate: 50 + d(100), until: d(3) ? WEEKS : d(14) }));
    const have = [...new Set(people.map((p) => p.skill))];
    const items: Data["items"] = Array.from({ length: 1 + d(9) }, (_, i) => ({ code: `I${i}`, name: "x", state: i && !d(6) ? "shipped" : "open", live: 1, must: !d(4), due: 1 + d(13), value: d(9) * 1000, minWeeks: 1 + d(13), after: i && !d(3) ? `I${d(i)}` : null, needs: Object.fromEntries(have.filter(() => d(3)).map((s) => [s, d(400)])) }));
    const log: Data["log"] = Array.from({ length: 1 + d(60) }, () => ({ week: 1 + d(16), person: `p${d(people.length)}`, charged: d(2) ? "RUN" : items[d(items.length)].code, ticket: "", type: ["incident", "build", "defect", "odd"][d(4)], about: "", hours: d(41) }));
    const data = { people, items, log };
    const set: Settings = { ...START, cover: d(2) ? "avg" : d(3), cap: d(3) * 40000, freeze: d(2) ? [12, 13] : [], choice: Object.fromEntries(items.filter(() => !d(5)).map((i) => [i.code, d(2) ? "keep" : "stop"])) };
    const e = evaluate(data, set);
    for (const o of e.options) {
      const cap = capacity(people, o.buys);
      for (const p of [o.plan, o.replay]) for (const s of have) for (let w = 0; w < WEEKS; w++) {
        const used = Object.values(p).reduce((a, x) => a + (x.used[s]?.[w] ?? 0), 0);
        const free = (p === o.plan ? o.free : o.replayFree)[s][w];
        expect(used).toBeLessThanOrEqual(free + 1e-6);
        expect(free).toBeLessThanOrEqual((cap[s]?.[w] ?? 0) + 1e-6);
      }
      for (const i of items.filter((x) => x.state === "open")) {
        const p = o.plan[i.code];
        if (p.land && o.kind !== "published") {
          expect(set.freeze).not.toContain(p.land);
          const before = items.find((x) => x.code === i.after);
          if (before?.state === "open") expect(o.plan[before.code].land).toBeLessThan(p.land);
        }
        const said = `${reason(i, p, e.musts.has(i.code))} ${trade(i.code, o, instead(data, set, o, i.code))}`;
        expect(said).not.toMatch(/undefined|null|NaN|but :/);
      }
      expect(note(items, set, e, o)).not.toMatch(/undefined|null|NaN/);
    }
    if (e.recommended) expect([e.recommended.faults, e.recommended.spend.total <= set.cap]).toEqual([[], true]);
    expect(advice(e, set).text).not.toMatch(/undefined|null|NaN/);
  }
}, 60000);
