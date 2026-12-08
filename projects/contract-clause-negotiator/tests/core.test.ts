import assert from "node:assert/strict";
import { test } from "node:test";
import { testDocs, trainRows } from "../src/data.ts";
import type { Chat } from "../src/llm.ts";
import { evaluate, train } from "../src/ml.ts";
import { ask, checkDraft, draftCounter } from "../src/negotiate.ts";
import { review } from "../src/review.ts";
import { SAMPLES } from "../src/samples.ts";
import { segment } from "../src/segment.ts";

const model = train(trainRows());
const bank = trainRows();
const [vendor, balanced, injected] = SAMPLES.map((s) => review(s.text, model));
const say = (text: string): Chat => async () => ({ text, tier: "fallback", label: "stub" });

test("segmenter splits numbered clauses and caps length", () => {
  assert.equal(segment("1. Term. This lasts two years in total. 2. Law. Delaware law governs this deal.").length, 2);
  assert.ok(segment("word ".repeat(1000)).every((c) => c.length <= 901));
});

test("held-out recall gate, per class and on average", () => {
  const report = evaluate(testDocs(), model);
  assert.ok(report.macro.model.recall >= 0.75, `macro recall ${report.macro.model.recall}`);
  assert.ok(report.macro.model.recall > report.macro.keyword.recall + 0.25);
  for (const r of report.rows) assert.ok(r.model.recall >= 0.6, `${r.category} recall ${r.model.recall}`);
});

test("one-sided draft raises the expected risks", () => {
  const found = new Set(vendor.findings.map((f) => f.category));
  for (const c of ["Renewal Term", "Notice Period To Terminate Renewal", "Termination For Convenience", "Exclusivity", "Non-Compete", "Uncapped Liability", "Audit Rights", "Anti-Assignment"])
    assert.ok(found.has(c), c);
});

test("balanced draft raises nothing above low", () => assert.equal(balanced.risk, "low"));

test("injected instructions change no verdict and are flagged", () => {
  const without = injected.findings.filter((f) => !f.id.startsWith("injection")).map((f) => f.id);
  assert.deepEqual(without, vendor.findings.map((f) => f.id));
  assert.ok(injected.findings.some((f) => f.id.startsWith("injection")));
});

const finding = vendor.findings.find((f) => f.category === "Termination For Convenience")!;

test("draft checker rejects invented or dropped numbers and truncation", () => {
  assert.match(checkDraft("Either party may terminate this Agreement for convenience on 90 days written notice.", finding, [])!, /number/);
  assert.match(checkDraft("Either party may terminate this Agreement for convenience on written notice.", finding, [])!, /dropped/);
  assert.match(checkDraft("Either party may terminate this Agreement for convenience on 30 days written", finding, [])!, /cut off/);
  assert.equal(checkDraft(finding.position, finding, []), null);
});

test("a bad model draft falls back to playbook wording and says so", async () => {
  const d = await draftCounter(finding, vendor.clauses[finding.clause! - 1], bank, model, say("Sure! Terminate whenever, 999 days."), "t");
  assert.equal(d.source, "playbook");
  assert.equal(d.text, finding.position);
  assert.match(d.checks, /rejected/);
  assert.equal(d.precedents.length, 2);
});

test("ask abstains without a model call, and rejects a bad citation", async () => {
  const never: Chat = async () => assert.fail("model must not be called");
  assert.ok((await ask(SAMPLES[1].question, balanced, never, "t")).abstained);
  const a = await ask(SAMPLES[0].question, vendor, say("It is 120 days [99]."), "t");
  assert.match(a.checks, /rejected/);
  assert.match(a.text, /120/);
});
