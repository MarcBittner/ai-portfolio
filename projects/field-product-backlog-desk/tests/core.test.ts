import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { toMarkdown } from "../src/backlog.js";
import { advance } from "../src/lifecycle.js";
import { sequence } from "../src/plan.js";
import { classify, classifyLocal } from "../src/roles.js";
import { seed } from "../src/seed.js";
import { isBoard } from "../src/validate.js";

test("commitments and their dependencies come before higher-value work", () => {
  const board = seed();
  const plan = sequence(board);
  assert.deepEqual(plan.order.slice(0, 2).map((p) => p.id), ["i1", "i3"]);
  assert.ok(plan.commitments.every((c) => c.onTime));
});

test("less capacity puts a commitment at risk", () => {
  const board = seed();
  board.pointsPerWeek = 4;
  assert.deepEqual(sequence(board).commitments.map((c) => c.onTime), [false, false]);
});

test("a buyer-only wish carries no value and is flagged", () => {
  const dash = sequence(seed()).order.at(-1)!;
  assert.equal(dash.id, "i6");
  assert.equal(dash.score, 0);
  assert.match(dash.warnings[0]!, /No end user/);
});

test("a dependency cycle is an error, not a loop", () => {
  const board = seed();
  board.items[0]!.dependsOn = ["i4"];
  assert.throws(() => sequence(board), /cycle/);
});

test("stage gates refuse without evidence and pass with it", () => {
  const board = seed();
  assert.deepEqual(advance(board, "i1"), { ok: false, stage: "build", missing: ["an evaluation run with the network off"] });
  board.items[0]!.evidence.offlineEval = "passed";
  assert.equal(advance(board, "i1").stage, "demo");
  assert.equal(advance(board, "i6").ok, false);
});

test("production needs the authorizing official's decision", () => {
  const board = seed();
  board.items[0]!.stage = "demo";
  assert.deepEqual(advance(board, "i1").missing, ["the authorizing official's recorded decision"]);
});

test("rules separate the four roles on the seeded visit", () => {
  for (const o of seed().observations) assert.equal(classify(o.text).role, o.role, o.text);
});

test("no local model, or an unusable answer, falls back to rules", async () => {
  const text = "Procurement needs a fixed price.";
  assert.equal((await classifyLocal(text, undefined, "m")).by, "rules");
  const bad = (async () => new Response(JSON.stringify({ response: "a general" }))) as typeof fetch;
  assert.equal((await classifyLocal(text, "http://local", "m", bad)).by, "rules");
  const down = (async () => Promise.reject(new Error("offline"))) as typeof fetch;
  assert.equal((await classifyLocal(text, "http://local", "m", down)).role, "buyer");
});

test("the committed BACKLOG.md matches the seeded board", () => {
  assert.equal(readFileSync("BACKLOG.md", "utf8"), toMarkdown(seed()));
});

test("malformed boards are rejected", () => {
  assert.ok(isBoard(seed()));
  assert.ok(!isBoard({ ...seed(), pointsPerWeek: 0 }));
  assert.ok(!isBoard({ ...seed(), items: [{}] }));
});
