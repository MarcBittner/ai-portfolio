import assert from "node:assert/strict";
import { test } from "node:test";
import { commission, decide, parseEvent } from "../src/decide.ts";
import type { Facts, Sale } from "../src/decide.ts";

const sale: Sale = { type: "sale", eventId: "e1", orderId: "O1", campaign: "c", amountCents: 4999, code: null, clickedCreator: "@a", clickAgeDays: 2 };
const facts: Facts = { codeOwner: null, rateBps: new Map([["@a", 1000], ["@b", 500]]), credit: null, saleSeen: false };

test("a code beats a link click", () => {
  const d = decide({ ...sale, code: "B" }, { ...facts, codeOwner: "@b" });
  assert.equal(d.kind === "credit" && d.creator, "@b");
});

test("a link click counts for seven days", () => {
  assert.equal(decide({ ...sale, clickAgeDays: 7 }, facts).kind, "credit");
  assert.equal(decide({ ...sale, clickAgeDays: 8 }, facts).kind, "nothing");
});

test("a missing rate is retried, not paid at zero", () => {
  assert.equal(decide(sale, { ...facts, rateBps: new Map() }).kind, "retry");
});

test("a refund takes back exactly what was credited, and waits for its sale", () => {
  const refund = { type: "refund", eventId: "r", orderId: "O1" } as const;
  assert.equal(decide(refund, facts).kind, "retry");
  const d = decide(refund, { ...facts, saleSeen: true, credit: { creator: "@a", commissionCents: 500 } });
  assert.equal(d.kind === "reverse" && d.commissionCents, -500);
});

test("money is whole cents and bad amounts are refused", () => {
  assert.equal(commission(4999, 1000), 500);
  assert.equal(parseEvent({ ...sale, amountCents: "49.00" }).ok, false);
  assert.equal(parseEvent({ ...sale, amountCents: 49.5 }).ok, false);
  assert.equal(parseEvent(sale).ok, true);
});
