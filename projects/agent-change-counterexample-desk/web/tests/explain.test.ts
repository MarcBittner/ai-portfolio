import { expect, test } from "vitest";
import { clientNote, reviewComment } from "../lib/explain";
import { checkCases, whatMatters } from "../lib/search";
import type { Case, Order, Settings } from "../lib/types";
import { native, sample } from "./native";

const agreed: Settings = { rounding: "line", maxStatements: 4 };
const order = (id: number, company: number): Order =>
  ({ id, company, placedAt: "2026-11-02 09:00:00", discountBp: 0, invoice: null, lines: [{ quantity: 1, unitCents: 1000 }] });
const tried = { own: false, testsPass: true };
const names = { 1: "Fernway", 2: "Osprey" };

test("the comment for the agent holds the rule, the case, the SQL of the wrong page and what makes it pass", async () => {
  const c: Case = { viewer: 1, pageSize: 1, late: null, orders: [order(1, 1), order(2, 2), order(3, 1)] };
  const result = await checkCases(native, sample(2), agreed, [c], { keepValues: true });
  const finding = result.findings[0]!;
  const text = reviewComment(finding, await whatMatters(native, sample(2), finding.smallest, "own", agreed), agreed, names);
  expect(text).toContain("Page 2 shows the buyer order 2, which belongs to another company.");
  expect(text).toContain("Order 2, Osprey, placed 2026-11-02 09:00:00");
  expect(text).toMatch(/Page 2 ran, from line \d+: SELECT .* AND o\.placed_at < :at OR o\.placed_at = :at AND o\.id < :id/);
  expect(text).toMatch(/makes it pass:\n- Put one second between order 3 and order 2/);
  expect(clientNote(result, tried)).toContain("a buyer can see an order that belongs to another company");
});

test("without a finding the client reads what was tried", async () => {
  const c: Case = { viewer: 1, pageSize: 1, late: null, orders: [order(1, 1), order(2, 1)] };
  const note = clientNote(await checkCases(native, sample(3), agreed, [c]), tried);
  expect(note).toContain("ready for you to try");
  expect(note).toContain("two orders placed in the same second, split by a page break");
  expect(note).not.toContain("a new order arriving");
});

test("the note does not call the client's own orders made-up, and does not promise a change whose own tests fail", async () => {
  const c: Case = { viewer: 1, pageSize: 1, late: null, orders: [order(1, 1), order(2, 1)] };
  const result = await checkCases(native, sample(3), agreed, [c, { ...c, pageSize: 2 }]);
  const own = clientNote(result, { own: true, testsPass: true });
  expect(own).toContain("on the orders we have, at 2 page sizes");
  expect(own).not.toContain("made-up");
  const failing = clientNote(result, { own: false, testsPass: false });
  expect(failing).toContain("holding the order history back");
  expect(failing).not.toContain("ready for you");
});
