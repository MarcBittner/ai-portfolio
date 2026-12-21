import assert from "node:assert/strict";
import { test } from "node:test";
import { buildAccounts } from "../src/data.ts";
import { findProblems, reviewRequest, runPilot, score } from "../src/analyze.ts";
import { handle } from "../src/server.ts";

const accounts = buildAccounts();

test("problems are found with no tickets to point at them", () => {
  const ps = findProblems(accounts);
  assert.equal(ps.length, 4);
  for (const p of ps) assert.ok(p.accounts.length >= 3, p.id);
  const filed = ps.reduce((s, p) => s + p.ticketsFiled, 0);
  const affected = new Set(ps.flatMap((p) => p.accounts)).size;
  assert.ok(filed < affected / 3, `${filed} tickets for ${affected} accounts`);
});

test("ranking is by score, highest first", () => {
  const ps = findProblems(accounts).map(score);
  assert.deepEqual(ps, [...ps].sort((x, y) => y - x));
});

test("a request the data contradicts is pushed back, one it supports is supported", () => {
  assert.equal(reviewRequest("R1", accounts)?.stance, "push back");
  assert.equal(reviewRequest("R2", accounts)?.stance, "push back");
  assert.equal(reviewRequest("R3", accounts)?.stance, "support");
  assert.equal(reviewRequest("R9", accounts), null);
});

test("a pilot can say to stop", () => {
  assert.equal(runPilot("P2", accounts)?.decision, "ship wider");
  assert.equal(runPilot("P4", accounts)?.decision, "kill");
  assert.equal(runPilot("P9", accounts), null);
});

test("routes", () => {
  assert.equal(handle("GET", "/health").status, 200);
  assert.equal(handle("GET", "/").status, 200);
  assert.equal(handle("GET", "/api/requests/R1").status, 200);
  assert.equal(handle("GET", "/api/requests/R7").status, 404);
  assert.equal(handle("POST", "/api/pilot/P1").status, 200);
});
