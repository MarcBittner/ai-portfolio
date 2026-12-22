import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { createApp } from "../src/app";
import { Desk, runChecks } from "../src/desk";
import { changes } from "../src/rules";

const failing = (id: string) => {
  const desk = new Desk();
  return runChecks(changes.find((c) => c.id === id)!, desk.subs).filter((c) => !c.pass).map((c) => c.name);
};

test("the first draft is caught: ticking every box pays full marks", () => {
  assert.ok(failing("partial-credit").includes("Ticking every box earns at most half"));
});

test("the revised draft and the comma change pass every check", () => {
  assert.deepEqual(failing("partial-credit-revised"), []);
  assert.deepEqual(failing("thousands-separators"), []);
});

test("a failing change cannot be approved and an unapproved one cannot be released", () => {
  const desk = new Desk();
  assert.throws(() => desk.approve("partial-credit", "I read the diff and it looks fine to me"), /Blocked/);
  assert.throws(() => desk.advance("partial-credit-revised"), /Approve/);
  assert.throws(() => desk.approve("partial-credit-revised", "ok"), /20 characters/);
});

test("release moves one section at a time and rollback restores the old rule", () => {
  const desk = new Desk();
  const change = changes[1];
  const q1 = { id: "q1", kind: "multi" as const, prompt: "", choices: ["a", "b", "c"], key: [0, 1], points: 2 };
  desk.approve(change.id, "Checked the moved scores for the pilot section");
  desk.advance(change.id);
  assert.deepEqual(desk.impact(change).map((s) => s.live), [true, false, false, false]);
  assert.equal(desk.liveRule(q1, "Section A")(q1, [0]), 1);
  assert.equal(desk.liveRule(q1, "Section B")(q1, [0]), 0);
  desk.rollback(change.id);
  assert.equal(desk.liveRule(q1, "Section A")(q1, [0]), 0);
});

test("the API serves state without answer keys and rejects a malformed answer", async () => {
  const server = createApp().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    const state = await (await fetch(`${base}/api/state`)).json();
    assert.ok(state.items.every((i: object) => !("key" in i)));
    const bad = await fetch(`${base}/api/changes/partial-credit/preview`, { method: "POST", body: JSON.stringify({ itemId: "q1", answer: "x" }) });
    assert.equal(bad.status, 400);
  } finally {
    server.close();
  }
});
