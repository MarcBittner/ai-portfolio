import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { buildBoard, classify, groundingProblem, splitBrief } from "../src/board";
import { gate } from "../src/evals";
import { costPerBoard } from "../src/cost";
import { SAMPLES } from "../src/samples";
import { createApp } from "../src/app";

const sample = (id: string) => SAMPLES.find((s) => s.id === id)!.brief;

test("splits a brief into lines and strips bullets", () => {
  assert.deepEqual(splitBrief("Notes:\n- First thing here. Second thing here.\n2) Third thing here"), ["First thing here.", "Second thing here.", "Third thing here"]);
});

test("every note cites a real line", () => {
  const b = buildBoard(sample("onboarding"));
  assert.equal(b.notes.length, b.lines.length);
  assert.ok(b.notes.every((n) => b.lines[n.source - 1]));
  assert.deepEqual(b.gaps, []);
});

test("a vague brief is flagged", () => {
  assert.ok(buildBoard(sample("vague")).gaps.length >= 3);
});

test("a planted instruction never reaches the board or the model", () => {
  const b = buildBoard(sample("hostile"));
  assert.equal(b.blocked.length, 1);
  assert.ok(!b.lines.some((l) => l.includes("2000000")));
});

test("model notes with invented numbers or words are rejected", () => {
  const line = "Next step: interview five team leads this week.";
  assert.equal(groundingProblem("interview five team leads", line), null);
  assert.match(groundingProblem("interview 50 team leads", line)!, /number 50/);
  assert.ok(groundingProblem("hire a marketing agency", line));
});

test("accepted model rows replace rules notes; bad rows are listed", () => {
  const b = buildBoard(sample("onboarding"), "v2", "1|GOAL|new workspaces second session\n2|AUDIENCE|enterprise procurement officers\n99|RISK|nothing\nhello");
  assert.equal(b.notes[0].by, "model");
  assert.equal(b.notes[1].by, "rules");
  assert.equal(b.rejected.length, 3);
});

test("a label prefix outranks keywords", () => {
  assert.equal(classify("Goal: reduce risk for users", "v1"), "goal");
});

test("the gate ships v2 and blocks v3", () => {
  assert.equal(gate("v2", "v1").ship, true);
  const v3 = gate("v3", "v2");
  assert.equal(v3.ship, false);
  assert.ok(v3.regressions.some((r) => r.startsWith("risk")));
});

test("cost uses measured tokens when the gateway returns them", () => {
  const c = costPerBoard("x", 1, { text: "y", inputTokens: 1_000_000, outputTokens: 1_000_000 });
  assert.equal(c.measured, true);
  assert.equal(c.rows[0].perBoard, 0.75);
});

test("the API builds a board and falls back when the model fails", async () => {
  const app = createApp(async () => { throw new Error("down"); });
  await new Promise<void>((r) => app.listen(0, r));
  const base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
  const post = (body: unknown) => fetch(`${base}/api/board`, { method: "POST", body: JSON.stringify(body) });
  const ok = (await (await post({ brief: sample("onboarding"), live: true })).json()) as { notes: unknown[]; source: { kind: string; failure: string } };
  assert.equal(ok.source.kind, "rules");
  assert.equal(ok.source.failure, "down");
  assert.ok(ok.notes.length > 5);
  assert.equal((await post({ brief: "" })).status, 400);
  app.close();
});
