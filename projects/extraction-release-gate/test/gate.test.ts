import assert from "node:assert/strict";
import { test } from "node:test";
import { DOCS, RUNS } from "../web/data.ts";
import { checkDoc, gate, numbersIn, scoreRun, toCsv } from "../web/gate.ts";

const current = () => scoreRun(DOCS, RUNS.current);
const candidate = () => scoreRun(DOCS, RUNS.candidate);
const codes = (run: "current" | "candidate", doc: number, field: "revenue" | "netDebt" | "ebitda") =>
  checkDoc(DOCS[doc]!, RUNS[run][DOCS[doc]!.id]!)[field].map((f) => f.code);

test("checks catch a unit slip, a budget figure and an invented quote", () => {
  assert.deepEqual(codes("current", 1, "revenue"), ["number", "sum"]);
  assert.deepEqual(codes("current", 2, "revenue"), ["period", "sum"]);
  assert.deepEqual(codes("candidate", 3, "netDebt"), ["citation"]);
});

test("a wrong definition passes the checks and only the labelled set finds it", () => {
  assert.deepEqual(codes("candidate", 0, "ebitda"), []);
  assert.equal(candidate().silent, 1);
});

test("the gate blocks the new prompt although it is more often right", () => {
  assert.ok(candidate().correct > current().correct);
  const v = gate(current(), candidate(), 0);
  assert.equal(v.ship, false);
  assert.match(v.reasons.join(" "), /reach the client/);
});

test("the gate passes a prompt with no silent error and nothing broken", () => {
  const fixed = { ...RUNS.candidate, d1: RUNS.current.d1!, d4: { ...RUNS.candidate.d4, netDebt: { value: 850000, quote: "net debt of $850,000" } } };
  assert.equal(gate(current(), scoreRun(DOCS, fixed), 0).ship, true);
});

test("held values stay out of the export until a person sets them", () => {
  assert.match(toCsv(DOCS, current(), {}), /Northfield[^\n]*,revenue,,held for review/);
  assert.match(toCsv(DOCS, current(), { "d2.revenue": 2310000 }), /,revenue,2310000,reviewed by a person/);
});

test("amounts are read with their units", () => {
  assert.deepEqual(numbersIn("was $6.8 million", 1), [6800000]);
  assert.deepEqual(numbersIn("Total revenue: $2,310", 1000), [2310000]);
});
