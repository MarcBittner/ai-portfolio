import { expect, test } from "vitest";
import { conflicts, cuts, keyOf, knots, safeFollowers } from "./knots";
import { ep } from "./testing";

const APP = [
  ep("POST /visits", [[8, "audit:insert", "payments:insert", "visits:insert"]], ["patients"]),
  ep("POST /webhook", [[7, "audit:insert", "payments:update:status", "visits:update:paid"]]),
  ep("POST /letters", [[5, "audit:insert", "letters:insert", "visits:update:letter_sent"]], ["patients"]),
  ep("PATCH /patients/:id", [[4, "audit:insert", "patients:update:phone"]]),
  ep("POST /documents", [[3, "audit:insert", "documents:insert", "patients:update:documents_count"]]),
  ep("GET /visits/:id", [], ["patients", "visits"]),
];
const names = (follows: Set<string>) => knots(APP, follows).map((k) => k.tables.join("+"));

test("a history table that everybody writes ties the whole app into one knot", () => {
  expect(names(new Set())).toEqual(["audit+documents+letters+patients+payments+visits"]);
});

test("history tables and derived columns are safe to follow, money is not", () => {
  const safe = safeFollowers(APP);
  expect(safe.filter((s) => s.why === "history").map((s) => s.endpoint)).toHaveLength(5);
  expect(safe.filter((s) => s.why === "derived").map((s) => keyOf(s.endpoint, s.table))).toEqual(["POST /documents > patients"]);
  expect(safe.some((s) => s.table === "payments")).toBe(false);
});

test("a table that is ever changed, or read back in the same request, is no history table", () => {
  const changed = [...APP, ep("DELETE /audit", [[1, "audit:delete"]])];
  expect(safeFollowers(changed).some((s) => s.table === "audit")).toBe(false);
  const readBack = APP.map((e) => (e.id === "POST /letters" ? { ...e, reads: [{ table: "audit", count: 1, fresh: true }] } : e));
  expect(safeFollowers(readBack).some((s) => s.table === "audit")).toBe(false);
});

test("an insert-only table with one writer is not called history", () => {
  const app = [...APP, ep("POST /refunds", [[2, "payments:update:status", "refunds:insert"]])];
  expect(safeFollowers(app).some((s) => s.table === "refunds")).toBe(false);
});

test("letting the safe writes follow falls apart into the real knots", () => {
  const follows = new Set(safeFollowers(APP).map((s) => keyOf(s.endpoint, s.table)));
  expect(names(follows)).toEqual(["letters+payments+visits", "patients", "documents"]);
});

test("a transaction whose writes would all follow keeps one owner", () => {
  const app = [ep("POST /ping", [[2, "patients:update:last_seen_at"]])];
  expect(knots(app, new Set([keyOf("POST /ping", "patients")])).map((k) => k.tables)).toEqual([["patients"]]);
});

test("the one decision that would split the biggest knot, with its price", () => {
  const follows = new Set(safeFollowers(APP).map((s) => keyOf(s.endpoint, s.table)));
  const options = cuts(APP, follows);
  // visits and payments are tied twice, by booking and by the webhook. Letters hang on one transaction only.
  expect(options.map((c) => [c.endpoint, c.table, c.count, c.parts])).toEqual([["POST /letters", "visits", 5, [["letters"], ["payments", "visits"]]]]);
});

test("moving booking alone: who is left behind with the same tables", () => {
  const c = conflicts(APP, new Set(), new Set(["POST /visits"]));
  expect(c.tables).toEqual(["audit", "payments", "visits"]);
  expect(c.second.map((x) => x.endpoint)).toEqual(["POST /webhook"]);
  expect(c.split.map((x) => [x.endpoint, x.count, x.stay])).toEqual([
    ["POST /letters", 5, ["letters"]], ["PATCH /patients/:id", 4, ["patients"]], ["POST /documents", 3, ["documents", "patients"]],
  ]);
});

test("a whole knot moves without a conflict", () => {
  const follows = new Set(safeFollowers(APP).map((s) => keyOf(s.endpoint, s.table)));
  const c = conflicts(APP, follows, new Set(["POST /visits", "POST /webhook", "POST /letters"]));
  expect([c.split, c.second]).toEqual([[], []]);
});
