import { test } from "node:test";
import assert from "node:assert/strict";
import { featureAt, parse, run } from "../src/lang";
import { applyEdit } from "../src/codemod";
import { Session } from "../src/sync";
import { planFromModel } from "../src/planner";
import { evaluate } from "../src/evals";
import { FILES } from "../src/samples";
import { createApp } from "../src/app";

const bracket = FILES["bracket.part"];

test("sample files run", () => {
  for (const source of Object.values(FILES)) assert.equal(run(source).ok, true);
});

test("variables and arithmetic resolve", () => {
  const r = run("w = 40\na = box(x: 0 - w / 2 + 10, width: (w - 4) * 2)");
  assert.ok(r.ok);
  assert.deepEqual([r.solids[0].x, r.solids[0].width], [-10, 72]);
});

test("errors point at the offending text", () => {
  const source = "a = box(width: nope)";
  const r = run(source);
  assert.ok(!r.ok);
  assert.equal(source.slice(r.error.span.from, r.error.span.to), "nope");
});

test("a cursor position maps to the shape around it", () => {
  const p = parse(bracket);
  assert.ok(p.ok);
  assert.equal(featureAt(p.program, bracket.indexOf("radius: 14")), "boss");
});

test("an edit changes one value and keeps comments and spacing", () => {
  const r = applyEdit(bracket, { op: "set", target: "boss", param: "height", value: 20 });
  assert.ok(r.ok);
  assert.equal(r.source, bracket.replace("radius: 14, height: 12", "radius: 14, height: 20"));
});

test("a missing parameter is inserted", () => {
  const r = applyEdit("a = box(width: 5) // keep me", { op: "set", target: "a", param: "depth", value: 9 });
  assert.ok(r.ok);
  assert.equal(r.source, "a = box(width: 5, depth: 9) // keep me");
});

test("an edit that would break the model is refused", () => {
  assert.equal(applyEdit(bracket, { op: "variable", target: "width", value: 1 }).ok, false);
  assert.equal(applyEdit(bracket, { op: "set", target: "boss", param: "width", value: 3 }).ok, false);
});

test("added holes get unique names", () => {
  const first = applyEdit(bracket, { op: "addHole", target: "plate" });
  assert.ok(first.ok);
  const second = applyEdit(first.source, { op: "addHole", target: "plate" });
  assert.ok(second.ok);
  assert.match(second.source, /hole1 = [\s\S]*hole2 = /);
});

// Regression: a slow older run used to overwrite the newer one on screen.
test("guarded sync drops a reply that arrives out of order", () => {
  const s = new Session("a");
  const old = s.submit("a", "p = box(height: 1)");
  const fresh = s.submit("a", "p = box(height: 2)");
  s.receive({ ...fresh, result: run(fresh.source) });
  assert.equal(s.receive({ ...old, result: run(old.source) }).outcome, "dropped");
  assert.equal(s.view.solids[0].height, 2);
  assert.equal(s.inSync(), true);
});

test("naive sync reproduces the bug", () => {
  const s = new Session("a", "naive");
  const old = s.submit("a", "p = box(height: 1)");
  const fresh = s.submit("a", "p = box(height: 2)");
  s.receive({ ...fresh, result: run(fresh.source) });
  s.receive({ ...old, result: run(old.source) });
  assert.equal(s.view.solids[0].height, 1);
  assert.equal(s.inSync(), false);
  assert.equal(s.pending(), false);
});

test("a reply for a file that is no longer open does not replace the view", () => {
  const s = new Session("a");
  const job = s.submit("a", "p = box()");
  s.open("b");
  s.receive({ ...job, result: run(job.source) });
  assert.equal(s.view.file, "b");
  s.open("a");
  assert.equal(s.view.solids.length, 1);
});

test("a broken edit keeps the last good model", () => {
  const s = new Session("a");
  const good = s.submit("a", "p = box()");
  s.receive({ ...good, result: run(good.source) });
  const bad = s.submit("a", "p = box(");
  s.receive({ ...bad, result: run(bad.source) });
  assert.equal(s.view.solids.length, 1);
  assert.ok(s.view.error);
});

test("a model may not invent numbers, shapes or operations", () => {
  const ask = "make the boss 20 tall";
  assert.equal(planFromModel('{"op":"set","target":"boss","param":"height","value":20}', ask, bracket).ok, true);
  assert.equal(planFromModel('{"op":"set","target":"boss","param":"height","value":99}', ask, bracket).ok, false);
  assert.equal(planFromModel('{"op":"set","target":"ghost","param":"height","value":20}', ask, bracket).ok, false);
  assert.equal(planFromModel('{"op":"drop","target":"boss","value":20}', ask, bracket).ok, false);
  assert.equal(planFromModel("sure thing", ask, bracket).ok, false);
});

test("every planner case passes", () => {
  const r = evaluate();
  assert.deepEqual(r.rows.filter((x) => !x.pass), []);
});

test("the API answers, and falls back to rules when the model fails", async () => {
  const server = createApp(async () => { throw new Error("The free model is busy"); });
  await new Promise<void>((done) => server.listen(0, done));
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const res = await fetch(`${base}/api/plan`, { method: "POST", body: JSON.stringify({ request: "make the boss 20 tall", source: bracket, live: true }) });
    const body = (await res.json()) as { ok: boolean; by: string; note: string; summary: string };
    assert.deepEqual([body.ok, body.by, body.summary], [true, "rules", "Set boss.height to 20"]);
    assert.match(body.note, /busy/);
  } finally {
    server.close();
  }
});
