import { expect, test } from "vitest";
import { type Item, type Quarter, best, capacity, fits, judge, options, worth } from "./plan";
import { DRAFT, sample } from "./sample";

const item = (id: string, value: number, backend: number, more: Partial<Item> = {}): Item =>
  ({ id, name: id, value, signed: false, weeks: { backend, cloud: 0, mobile: 0, qa: 0 }, cost: 0, effect: {}, ...more });

const quarter = (items: Item[], more: Partial<Quarter> = {}): Quarter => ({
  ...sample(), items,
  team: [{ name: "A", skill: "backend", weeks: 10 }], support: 0,
  ...more,
});

test("weeks left after the share for support and incidents", () => {
  const q = quarter([], { team: [{ name: "A", skill: "backend", weeks: 12 }, { name: "B", skill: "backend", weeks: 8 }], support: 25 });
  expect(capacity(q)).toEqual({ backend: 15, cloud: 0, mobile: 0, qa: 0 });
});

test("without a delivery problem the plan with the most revenue wins", () => {
  // 10 weeks: 6 + 4 brings 90, the single 9-week item brings 80
  const q = quarter([item("a", 50, 6), item("b", 40, 4), item("c", 80, 9)], { days: [] });
  expect(best(q)?.sort()).toEqual(["a", "b"]);
});

test("the alert promise comes before a signed contract, and that before other revenue", () => {
  const lane = item("lane", 0, 6, { effect: { lane: 1 } });
  const q = quarter([lane, item("signed", 10, 4, { signed: true }), item("big", 500, 4)], {
    days: [{ id: "noon", name: "Noon", people: 1, routine: 2_000_000, smsDown: false, zoneLost: false }],
  });
  expect(best(q)?.sort()).toEqual(["lane", "signed"]);
});

test("the search equals trying every subset", () => {
  const s = sample();
  const all = s.items.length;
  const score = (ids: string[]) => { const j = judge(s, ids); return [-j.broken, j.signedKept, j.value - j.cost, -j.weeksUsed]; };
  const found = score(best(s)!);
  for (let m = 0; m < 1 << all; m++) {
    const ids = s.items.filter((_, i) => m & (1 << i)).map((i) => i.id);
    if (!fits(s, ids)) continue;
    const other = score(ids);
    const k = found.findIndex((v, i) => Math.abs(v - other[i]) > 1e-9);
    if (k >= 0) expect(found[k]).toBeGreaterThan(other[k]);
  }
}, 60_000);

test("a person more is worth what it brings back minus what it costs", () => {
  // one more backend engineer for 10 weeks makes room for the item worth 80
  const q = quarter([item("a", 50, 10), item("b", 80, 10)], { days: [], contractorWeeks: 10, contractorCost: 30, hireWeeks: 3, hireCost: 20 });
  const c = options(q).find((o) => o.kind === "contractor" && o.skill === "backend")!;
  expect(c).toMatchObject({ brings: ["a"], gain: 50, net: 20 });
  expect(options(q).find((o) => o.kind === "hire" && o.skill === "backend")).toMatchObject({ gain: 0, net: -20 });
});

test("in the sample the text throughput alone saves no day, and the plan needs it all the same", () => {
  const q = sample(), plan = best(q);
  const w = worth(q, plan).find((x) => x.item.id === "NUMBERS")!;
  expect(w.alone).toBe(0);
  expect(w.without.length).toBeGreaterThan(0);
  expect(judge(q, DRAFT).broken).toBe(4);
  expect(judge(q, plan).broken).toBe(0);
});

test("when a cloud engineer leaves, a signed contract no longer fits, and the cheaper of two ways back comes first", () => {
  const q = sample();
  q.team = q.team.filter((m) => m.name !== "Emeka");
  const plan = best(q);
  expect(judge(q, plan).broken).toBe(0);
  expect(plan).not.toContain("SSO");
  // The alert work takes all 9 cloud weeks. The contract needs 3 more: a hire gives exactly 3 for $45k, a contractor 10 for $55k.
  const [first, second] = options(q);
  expect([first.kind, first.skill, first.signed]).toEqual(["hire", "cloud", 1]);
  expect([second.kind, second.skill, second.signed]).toEqual(["contractor", "cloud", 1]);
  expect(first.brings).toContain("SSO");
});

test("the largest input is planned in time", () => {
  const q = sample();
  for (let i = q.items.length; i < 16; i++) q.items.push(item(`x${i}`, i, 1));
  const t = performance.now();
  options(q);
  expect(performance.now() - t).toBeLessThan(5000);
});
