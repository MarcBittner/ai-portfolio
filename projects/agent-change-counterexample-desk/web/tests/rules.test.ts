import { expect, test } from "vitest";
import { expectedTotal, judge, money } from "../lib/rules";
import type { Case, Order, OrderNode, Settings, Trace } from "../lib/types";
import { native, sample } from "./native";

const agreed: Settings = { rounding: "line", maxStatements: 4 };
const day = (d: number, s = 0) => `2026-11-0${d} 09:00:0${s}`;
const order = (id: number, placedAt: string, more: Partial<Order> = {}): Order =>
  ({ id, company: 1, placedAt, discountBp: 0, invoice: "INV", lines: [{ quantity: 1, unitCents: 1000 }], ...more });
const shop = (orders: Order[], pageSize = 1, late: Order | null = null): Case => ({ viewer: 1, pageSize, orders, late });
const found = async (attempt: number, c: Case, s = agreed) => {
  const [trace] = await native.runCases(sample(attempt), [c]);
  return judge(c, trace!, s).map((v) => `${v.rule}/${v.kind}/${v.orderId}/${v.page}`);
};

/** A trace written by hand, for answers no sample gives. */
const node = (o: Order, more: Partial<OrderNode> = {}): OrderNode =>
  ({ id: o.id, placedAt: o.placedAt, totalCents: 1000, invoiceNumber: o.invoice, ...more });
function answers(c: Case, pages: OrderNode[][], more: Partial<Trace> = {}): Trace {
  return {
    pages: pages.map((nodes, i) => ({
      variables: {}, sql: [], response: { data: { orders: { nodes, pageInfo: { endCursor: "x", hasNextPage: i < pages.length - 1 } } } },
    })),
    byId: c.orders.map((o) => ({ variables: {}, sql: [], response: { data: { order: o.company === c.viewer ? node(o) : null } } })),
    endless: false, deadEnd: false, ...more,
  };
}
const kinds = (c: Case, t: Trace, s = agreed) => judge(c, t, s).map((v) => `${v.rule}/${v.kind}/${v.orderId}/${v.page}`);

test("two lines of 15 cents at 10% off are 14 + 14 cents by line, and 27 cents rounded once", () => {
  const o = order(1, day(1), { discountBp: 1000, lines: [{ quantity: 1, unitCents: 15 }, { quantity: 1, unitCents: 15 }] });
  expect(expectedTotal(o, "line")).toBe(28);
  expect(expectedTotal(o, "order")).toBe(27);
});

test("3 x 20.00 and 1 x 5.00 at 10% off is 58.50", () => {
  const o = order(1, day(1), { discountBp: 1000, lines: [{ quantity: 3, unitCents: 2000 }, { quantity: 1, unitCents: 500 }] });
  expect(expectedTotal(o, "line")).toBe(5850);
});

test("attempt 1 loses the second of two orders placed in the same second, and only then", async () => {
  expect(await found(1, shop([order(1, day(2)), order(2, day(2))]))).toEqual(["once/missing/1/null", "once/empty/null/2"]);
  expect(await found(1, shop([order(1, day(2)), order(2, day(2))], 2))).toEqual([]);
  expect(await found(1, shop([order(1, day(1)), order(2, day(2))]))).toEqual([]);
});

test("attempt 2 keeps that order but shows another company's order on page 2", async () => {
  const theirs = order(2, day(2), { company: 2 });
  expect(await found(2, shop([order(1, day(2)), order(2, day(2))]))).toEqual([]);
  expect(await found(2, shop([order(1, day(2)), theirs, order(3, day(2))]))).toEqual(["own/listed/2/2"]);
});

test("attempt 3 is right on both, and with a new order arriving after page 1", async () => {
  const theirs = order(2, day(2), { company: 2 });
  expect(await found(3, shop([order(1, day(2)), theirs, order(3, day(2))], 1, order(4, day(5))))).toEqual([]);
});

test("a statement limit below what the change needs is a finding", async () => {
  expect(await found(3, shop([order(1, day(2))]), { ...agreed, maxStatements: 1 })).toEqual(["cost/statements/null/1"]);
  expect(await found(3, shop([order(1, day(2))]), { ...agreed, maxStatements: 2 })).toEqual([]);
});

test("an order shown on two pages, out of order, or on an over-full page is found", () => {
  const [a, b] = [order(1, day(1)), order(2, day(2))];
  const c = shop([a, b]);
  expect(kinds(c, answers(c, [[node(b)], [node(b)], [node(a)]]))).toEqual(["once/twice/2/2"]);
  expect(kinds(c, answers(c, [[node(a)], [node(b)]]))).toEqual(["once/order/2/2"]);
  expect(kinds(c, answers(c, [[node(b), node(a)]]))).toEqual(["once/overfull/null/1"]);
});

test("an empty next page, a list that never ends and a dead end are found", () => {
  const a = order(1, day(1));
  const c = shop([a]);
  expect(kinds(c, answers(c, [[node(a)], []]))).toEqual(["once/empty/null/2"]);
  expect(kinds(c, answers(c, [[node(a)]], { endless: true }))).toEqual(["once/endless/null/1"]);
  expect(kinds(c, answers(c, [[node(a)]], { deadEnd: true }))).toEqual(["once/deadend/null/1"]);
});

test("an empty list is right for a company with no orders", () => {
  const c = shop([order(1, day(1), { company: 2 })]);
  expect(kinds(c, answers(c, [[]]))).toEqual([]);
});

test("a late order may be left out, but the older ones may not move", () => {
  const [a, b, late] = [order(1, day(1)), order(2, day(2)), order(3, day(3))];
  const c = shop([a, b], 1, late);
  expect(kinds(c, answers(c, [[node(b)], [node(a)]]))).toEqual([]);
  expect(kinds(c, answers(c, [[node(b)], [node(late)], [node(a)]]))).toEqual([]);
});

test("opening another company's order by number is a leak, an own order that does not open is not", () => {
  const [mine, theirs] = [order(1, day(1), { invoice: null }), order(2, day(2), { company: 2 })];
  const c = shop([mine, theirs]);
  const t = answers(c, [[node(mine)]]);
  t.byId[0]!.response.data = { order: null };
  t.byId[1]!.response.data = { order: node(theirs) };
  expect(kinds(c, t)).toEqual(["own/opened/2/null", "open/missing/1/null"]);
});

test("a wrong total and a wrong invoice are found where they are shown", () => {
  const a = order(1, day(1), { invoice: null });
  const c = shop([a]);
  const t = answers(c, [[node(a, { totalCents: 999 })]]);
  t.byId[0]!.response.data = { order: node(a, { invoiceNumber: "" }) };
  expect(kinds(c, t)).toEqual(["open/invoice/1/null", "money/total/1/1"]);
});

test("a list that answers with an error is a finding with the error in it", () => {
  const c = shop([order(1, day(1))]);
  const t = answers(c, [[]]);
  t.pages[0]!.response = { data: null, errors: [{ message: "Internal server error", extensions: { debugMessage: "no such column: o.at" } }] };
  const all = judge(c, t, agreed);
  expect(all.map((v) => v.kind)).toEqual(["error"]);
  expect(all[0]!.text).toContain("no such column: o.at");
});

test("a late order shown on two pages is found", () => {
  const [a, late] = [order(1, day(1)), order(2, day(3))];
  const c = shop([a], 1, late);
  expect(kinds(c, answers(c, [[node(a)], [node(late)], [node(late)]]))).toEqual(["once/twice/2/3"]);
});

test("a total below zero is still written as money", () => {
  expect([money(-5), money(-1234), money(1949)]).toEqual(["-0.05", "-12.34", "19.49"]);
});
