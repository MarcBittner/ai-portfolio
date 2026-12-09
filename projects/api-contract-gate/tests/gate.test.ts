import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runEval } from "../src/evalset.js";
import { runGate } from "../src/gate.js";
import type { Chat } from "../src/llm.js";
import { noticeProblem, parseChoices, repair } from "../src/repair.js";
import { loadText, SpecError } from "../src/spec.js";

const read = (n: string) => readFileSync(`samples/${n}.yaml`, "utf8");
const base = read("base");
const silent: Chat = async () => ({ text: "", tier: "off", label: "off" });
const says = (text: string): Chat => async () => ({ text, tier: "fallback", label: "test" });

test("the base spec passes against itself and every team compiles", () => {
  const r = runGate(base, base);
  assert.equal(r.verdict, "PASS");
  assert.deepEqual(r.errors, []);
});

test("additive sample passes", () => assert.equal(runGate(base, read("safe-addition")).verdict, "PASS"));

test("rename sample blocks and names the teams that stop compiling", () => {
  const r = runGate(base, read("rename-and-require"));
  assert.equal(r.verdict, "BLOCK");
  assert.deepEqual(r.brokenTeams.sort(), ["console-ui", "onboarding"]);
});

test("every labelled edit is classified correctly", () => {
  const r = runEval(base);
  assert.deepEqual(r.rows.filter((x) => !x.ok), []);
});

for (const name of ["rename-and-require", "remove-endpoint"]) {
  test(`repair turns ${name} green without a model`, async () => {
    const r = await repair(base, read(name), silent);
    assert.equal(r.before.verdict, "BLOCK");
    assert.equal(r.after.verdict, "PASS", JSON.stringify([r.after.changes, r.after.errors, r.after.lint]));
    assert.ok(r.steps.every((s) => s.chosenBy !== "model"));
  });
}

test("a model choice outside the allowed list is ignored", async () => {
  const changes = runGate(base, read("rename-and-require")).changes.filter((c) => c.severity === "breaking");
  const required = changes.find((c) => c.kind === "became-required")!;
  assert.equal(parseChoices(`${required.id}: restore`, changes).size, 0);
  assert.equal(parseChoices(`${required.id}: optional\nc99: restore`, changes).size, 1);
});

test("a valid model choice is applied and attributed", async () => {
  const head = read("remove-endpoint");
  const c = runGate(base, head).changes.find((x) => x.kind === "op-removed")!;
  const r = await repair(base, head, says(`${c.id}: restore`));
  assert.equal(r.steps.find((s) => s.change === c.id)!.chosenBy, "model");
  assert.doesNotMatch(r.spec, /x-sunset/);
});

test("a notice naming an unaffected team is rejected", () => {
  const r = runGate(base, read("rename-and-require"));
  const teams = ["console-ui", "billing", "onboarding"];
  assert.match(noticeProblem("console-ui, onboarding and billing must update their callers soon.", r, teams)!, /billing/);
  assert.equal(noticeProblem("console-ui and onboarding: update your callers before the old field goes.", r, teams), null);
  assert.match(noticeProblem("console-ui and onboarding: the old field is removed on June 5, 2031.", r, teams)!, /date/);
});

test("names that could inject code into the generated client are rejected", () => {
  const evil = `paths:\n  /v1/x:\n    get:\n      operationId: "a(){};process.exit()"\n`;
  assert.throws(() => loadText(evil), SpecError);
});
