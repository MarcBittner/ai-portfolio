import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app.js";
import { report, REPORTS } from "../src/data.js";
import { canary, decide, inventedNumbers } from "../src/decide.js";
import type { Gateway } from "../src/model.js";

const says =
  (text: string, tier = "fallback"): Gateway =>
  async () => ({ text, tier, label: "test model" });

const step = (run: any, id: string) => run.trace.find((s: any) => s.step === id);

test("each report gets the action its evidence supports", () => {
  const actions = Object.fromEntries(REPORTS.map((r) => [r.id, decide(r).action]));
  assert.deepEqual(actions, {
    "stuck-deploys": "rollback",
    "missing-traces": "fix-forward",
    "run-timeouts": "config-change",
    "vague-slow": "ask-customer",
  });
});

test("the blocking outage ranks first and the vague report last", () => {
  const board = createApp(says("ok")).board();
  assert.equal(board[0].id, "stuck-deploys");
  assert.equal(board.at(-1)!.id, "vague-slow");
});

test("a release that landed long before the symptoms is not blamed", () => {
  const r = structuredClone(report("stuck-deploys")!);
  r.deploys[0].minutesAgo = r.startedMinutesAgo + 600;
  assert.equal(decide(r).suspectDeploy, null);
  assert.equal(decide(r).action, "fix-forward");
});

test("canary reverts at the first stage over budget", () => {
  assert.equal(canary(0.3).stages.length, 3);
  assert.deepEqual(canary(6.4), {
    stages: [{ trafficPct: 5, errorRate: 6.4, passed: false }],
    outcome: "auto-reverted",
  });
});

test("numbers missing from the evidence are caught", () => {
  assert.deepEqual(inventedNumbers("Fixed in 15 minutes for 38 tenants", "38 of 120 tenants"), ["15"]);
});

test("the workflow pauses for a person, then ships", async () => {
  const app = createApp(says("We can see builds failing in the deployer and are rolling the last release back."));
  const first = (await app.start("stuck-deploys"))!;
  assert.equal(first.status, "suspended");
  assert.equal(step(first, "canary-and-verify"), undefined);
  assert.equal(step(first, "human-approval").output.replySource, "model");
  const done = (await app.resume(first.runId, true, false))!;
  assert.equal(done.status, "success");
  assert.equal(step(done, "canary-and-verify").output.outcome, "shipped");
});

test("a bad fix is reverted and a run cannot be approved twice", async () => {
  const app = createApp(says("We are on it."));
  const first = (await app.start("stuck-deploys"))!;
  const done = (await app.resume(first.runId, true, true))!;
  assert.equal(step(done, "canary-and-verify").output.outcome, "auto-reverted");
  assert.equal(await app.resume(first.runId, true, false), null);
});

test("holding a run changes nothing", async () => {
  const app = createApp(says("We are on it."));
  const first = (await app.start("missing-traces"))!;
  const done = (await app.resume(first.runId, false, false))!;
  assert.equal(step(done, "canary-and-verify").output.outcome, "held");
});

test("an invented number or a dead model falls back to the code-written reply", async () => {
  const invented = (await createApp(says("Fixed in 7 minutes.")).start("stuck-deploys"))!;
  assert.equal(step(invented, "human-approval").output.replySource, "code");
  assert.match(step(invented, "human-approval").output.replyNote, /rejected/);
  const dead = (await createApp(async () => {
    throw new Error("down");
  }).start("stuck-deploys"))!;
  assert.equal(dead.status, "suspended");
  assert.equal(step(dead, "human-approval").output.replySource, "code");
});

test("a reply to a vague report must ask a question", async () => {
  const run = (await createApp(says("We will look into it.")).start("vague-slow"))!;
  assert.equal(step(run, "human-approval").output.replySource, "code");
  assert.match(step(run, "human-approval").output.reply, /\?/);
});
