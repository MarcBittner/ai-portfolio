import { expect, test } from "vitest";
import { advise, levers } from "./advise";
import { launch, quarter, team } from "./fixtures";
import { newsFor } from "./news";
import { run, sameMove } from "./plan";
import { sample } from "./sample";
import type { Move } from "./types";

const none = { science: 0, clinical: 0, privacy: 0, regulatory: 0 };
const flat = { members: 10000, helped: 4000, controlMembers: 10000, controlHelped: 4000 };

// a (flat beta) holds Clinical in weeks 2-5, so b gets weeks 6-7 and ships in 9. The quarter ends in week 6.
const blocked = () => quarter({
  weeks: 6,
  // Team t is at its smallest size: taking its people away would also slow a, which is stopping it by another name.
  teams: [team({ engineers: 4, smallest: 4 }), team({ id: "u", engineers: 4 }), team({ id: "spare", engineers: 8 })],
  launches: [
    launch({ id: "a", healthWeeks: 4, review: { ...none, clinical: 40 }, beta: flat }),
    launch({ id: "b", team: "u", healthWeeks: 4, review: { ...none, clinical: 20 } }),
  ],
});

test("the best plan clears the queue, and does not send engineers", () => {
  const q = blocked();
  const a = advise(q);
  expect(run(q, []).helped).toBe(0);
  expect(a.moves).toHaveLength(1);
  expect(["stop", "first"]).toContain(a.moves[0].kind);
  expect(a.result.helped).toBe(50);
  expect(a.only.people.helped).toBe(0);
  expect(a.exact).toBe(true);
});

test("the advice changes with the input: with Clinical hours to spare nothing is moved", () => {
  const q = blocked();
  q.hours.clinical = 60;
  expect(advise(q).moves).toEqual([]);
});

test("each move says what is lost without it", () => {
  const a = advise(blocked());
  expect(a.reasons).toHaveLength(1);
  expect(a.reasons[0].lost).toEqual(["b"]);
});

test("a must-ship launch is kept even when stopping it would help more members", () => {
  const q = quarter({
    weeks: 5, maxMoves: 1, teams: [team({ engineers: 4 })],
    launches: [launch({ id: "small", healthWeeks: 12, reach: 10, must: true }), launch({ id: "big", healthWeeks: 12, reach: 100000 })],
  });
  // 12 engineer-weeks = 3 weeks + 2 release = week 5: only one of the two fits.
  expect(advise(q).result.rows[0].inQuarter).toBe(true);
  q.launches[0].must = false;
  expect(advise(q).result.rows[1].inQuarter).toBe(true);
});

test("repair keeps decisions that still work when it can", () => {
  const q = blocked();
  const first: Move = { kind: "first", launch: "b" };
  const stop: Move = { kind: "stop", launch: "a" };
  expect(advise(q, [first]).moves).toEqual([first]);
  expect(advise(q, [stop]).moves).toEqual([stop]);
});

test("levers show the week each single change would give", () => {
  const l = levers(blocked(), [], "b");
  expect(l.find((x) => x.label.includes("engineer"))!.finish).toBe(9);
  expect(l.find((x) => x.label.includes("Clinical"))!.finish).toBeLessThan(9);
});

test("no plan of the sample beats the one it recommends, checked by brute force over single and double moves", () => {
  const q = sample();
  const best = advise(q);
  expect(best.exact).toBe(true);
  for (const x of best.moves) for (const y of best.moves) {
    expect(run(q, x === y ? [x] : [x, y]).helped).toBeLessThan(best.result.helped);
  }
});

// The story the README tells about the sample.
test("the sample: people alone change nothing, agents alone help some, the plan ships five of six", () => {
  const q = sample();
  const now = run(q, []);
  expect([now.shipped, now.helped]).toEqual([2, 31000]);
  const a = advise(q);
  expect([a.result.shipped, a.result.helped]).toEqual([5, 95750]);
  expect(a.moves.map((m) => m.kind).sort()).toEqual(["first", "narrow", "stop"]);
  expect(a.only.people.helped).toBe(31000);
  expect([a.only.agents.shipped, a.only.agents.helped]).toEqual([3, 52000]);
});

test("a reviewer on leave and a new ruling break the plan, and repair keeps part of it", () => {
  const q = sample();
  const plan = advise(q).moves;
  for (const n of newsFor(q).filter((x) => x.id !== "beta")) {
    const q2 = n.apply(q);
    const broken = run(q2, plan);
    const fixed = advise(q2, plan);
    expect(broken.helped, n.id).toBeLessThan(95750);
    expect(fixed.result.helped, n.id).toBeGreaterThan(broken.helped);
    expect(fixed.moves.filter((m) => plan.some((p) => sameMove(p, m))), n.id).toHaveLength(2);
  }
});

test("a new beta that works does not save the stopped launch: it still costs the others more than it brings", () => {
  const q = sample();
  const plan = advise(q).moves;
  const q2 = newsFor(q).find((n) => n.id === "beta")!.apply(q);
  expect(run(q2, []).rows[0].worth).toBeGreaterThan(35000);
  expect(advise(q2, plan).moves).toEqual(plan);
});

test("a large quarter is searched in steps and says so", () => {
  const q = sample();
  q.launches = Array.from({ length: 20 }, (_, i) => ({ ...q.launches[i % 7], id: `l${i}`, name: `l${i}`, needs: "" }));
  const a = advise(q);
  expect(a.exact).toBe(false);
  expect(a.result.helped).toBeGreaterThanOrEqual(run(q, []).helped);
});
