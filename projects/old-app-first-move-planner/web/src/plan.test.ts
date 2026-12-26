import { expect, test } from "vitest";
import { knots } from "./knots";
import { TEAM, interfaces, order, rewriteHours, stepHours, type Team } from "./plan";
import { ep } from "./testing";

const APP = [
  ep("POST /orders", [[8, "orders:insert"]], ["people"]),
  ep("PATCH /people", [[4, "people:update:phone"]]),
  ep("GET /orders/:id", [], ["orders", "people"]),
];
const team: Team = { ...TEAM, contractor: 40, inHouse: 40, ownShare: 0.5, guardShare: 0.5, base: 6, perWrite: 4, perRead: 1, feed: 5, call: 4, event: 3, contractEnd: 10, handover: 2, watch: 1, horizon: 20 };
const none = new Set<string>();
const all = knots(APP, none);
const [people, orders] = [all.find((k) => k.id === "people")!, all.find((k) => k.id === "orders")!];

test("hours of one endpoint: 6, and 4 a written table, and 1 a read table", () => {
  expect(rewriteHours(APP[0], team)).toBe(11);
  expect(rewriteHours(APP[2], team)).toBe(8);
});

test("moving orders first needs a feed each way", () => {
  // The new app reads people, which stay behind. The old order page reads orders, which left.
  expect([...interfaces(APP, none, new Set(["orders"]))].sort()).toEqual(["feed people to new", "feed orders to old"].sort());
  // 11 for the endpoint + 2 feeds of 5
  expect(stepHours(APP, none, none, orders, team)).toMatchObject({ rewrite: 11, bridges: 10, moves: ["POST /orders"] });
});

test("moving orders second takes the order page along and needs nothing new", () => {
  expect(stepHours(APP, none, new Set(["people"]), orders, team)).toMatchObject({ rewrite: 19, bridges: 0, moves: ["GET /orders/:id", "POST /orders"] });
});

test("a read inside a transaction must be fresh, so it is a call and not a feed", () => {
  const app = [ep("POST /orders", [[8, "orders:insert"]], ["people!"]), APP[1]];
  expect([...interfaces(app, none, new Set(["orders"]))]).toEqual(["call from POST /orders for people"]);
});

test("a write that follows later needs an event when its table is on the other side", () => {
  const app = [ep("POST /orders", [[8, "audit:insert", "orders:insert"]]), ep("POST /x", [[1, "audit:insert", "people:update:phone"]])];
  const follows = new Set(["POST /orders > audit", "POST /x > audit"]);
  expect([...interfaces(app, follows, new Set(["orders"]))]).toEqual(["event audit to old"]);
});

test("weeks, by hand", () => {
  // people: 10 h + feed to the old order page and to POST /orders (both old: one feed) = 15 h.
  // Half each at 40 h a week: 7.5 / 40. Then one week of watching.
  const o = order(APP, none, all, new Map([["PATCH /people", 5], ["POST /orders", 1]]), none, team);
  expect(o.steps.map((s) => s.knot.id)).toEqual(["people", "orders"]);
  expect(o.steps[0]).toMatchObject({ start: 0, hours: 15, alone: false });
  expect(o.steps[0].built).toBeCloseTo(0.1875);
  expect(o.steps[0].done).toBeCloseTo(1.1875);
});

test("contractors do not start what they cannot finish and hand over", () => {
  // 15 h and 19 h at 1 h a week each side: 7.5 weeks, then 9.5 weeks. Hand over by week 8 leaves room for neither with a week of watching.
  const slow = { ...team, contractor: 1, inHouse: 1 };
  const o = order(APP, none, all, new Map([["PATCH /people", 5]]), none, slow);
  expect(o.steps.every((s) => s.alone || s.done <= 8)).toBe(true);
  expect(o.left.length + o.steps.length).toBe(2);
});

test("guarded tables take the larger share of in-house hours", () => {
  const t = { ...team, ownShare: 0.2, guardShare: 0.6 };
  const o = order(APP, none, [people], new Map([["PATCH /people", 5]]), new Set(["people"]), t);
  expect(o.steps[0].own).toBeCloseTo(9);
  expect(order(APP, none, [people], new Map([["PATCH /people", 5]]), none, t).steps[0].own).toBeCloseTo(3);
});

test("no order beats the chosen one", () => {
  const app = [ep("A", [[1, "a:insert"]], ["b"]), ep("B", [[1, "b:insert"]], ["c"]), ep("C", [[1, "c:insert"]], ["a", "b"]), ep("D", [], ["a", "c"])];
  const ks = knots(app, none);
  const tickets = new Map([["A", 3], ["B", 9], ["C", 2]]);
  const t = { ...team, contractor: 4, inHouse: 4, contractEnd: 9, horizon: 16 };
  const best = order(app, none, ks, tickets, none, t);
  const perms = (xs: typeof ks): (typeof ks)[] => (xs.length < 2 ? [xs] : xs.flatMap((x, i) => perms([...xs.slice(0, i), ...xs.slice(i + 1)]).map((p) => [x, ...p])));
  for (const p of perms(ks)) expect(order(app, none, p, tickets, none, t, true).score).toBeLessThanOrEqual(best.score + 1e-9);
});

test("nothing to move, and nobody to do it", () => {
  expect(order([], none, [], new Map(), none, team).steps).toEqual([]);
  const idle = order(APP, none, all, new Map(), none, { ...team, contractor: 0, inHouse: 0 });
  expect(idle.steps).toEqual([]);
  expect(idle.left).toHaveLength(2);
});
