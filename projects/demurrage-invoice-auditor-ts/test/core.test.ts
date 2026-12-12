import assert from "node:assert/strict";
import { test } from "node:test";
import { checkLetter, checkProposal, datesIn } from "../src/ai.ts";
import { openDb } from "../src/db.ts";
import { Desk, DeskError } from "../src/desk.ts";
import { evaluate } from "../src/evaluate.ts";
import { ingest } from "../src/feeds.ts";
import { audit } from "../src/rules.ts";
import { AFTER_CONGESTION_NOTICE, SAMPLE_TOTALS } from "../src/truth.ts";

delete process.env.LLM_GATEWAY_URL;
const CONGESTION = "No empty return appointments were available on November 11 and November 12, 2026.";
const sample = () => audit(ingest().events);

test("eval gate passes", () => {
  assert.deepEqual(evaluate().failures, []);
});

test("findings add up to each disputed amount", () => {
  for (const r of sample().lines) {
    if (r.verdict === "dispute") assert.equal(r.findings.reduce((n, f) => n + f.amount, 0), r.overcharge);
  }
});

test("feed health", () => {
  const h = ingest().health;
  assert.equal(h.repeatsDropped, 1);
  assert.deepEqual(h.conflicts.map((c) => c.container), ["ZZZU1000008"]);
  assert.deepEqual(h.unmapped.map((u) => u.code), ["Reefer plug check"]);
});

test("dates in a notice", () => {
  assert.deepEqual(datesIn(CONGESTION), ["2026-11-11", "2026-11-12"]);
  assert.deepEqual(datesIn("slots unavailable November 3 through 5"), ["2026-11-03", "2026-11-05"]);
  assert.deepEqual(datesIn("February 31"), []);
});

for (const proposal of [
  { type: "no_appointment", from: "2026-11-01", to: "2026-11-12" },
  { type: "no_appointment", from: "2026-11-12", to: "2026-11-11" },
  { type: "waive_everything", from: "2026-11-11", to: "2026-11-12" },
  { type: "no_appointment", from: "soon" },
  null,
]) {
  test(`bad model proposal is refused: ${JSON.stringify(proposal)}`, () => {
    assert.equal(checkProposal(proposal, CONGESTION)[0], false);
  });
}

test("a notice changes the total only after a named person applies it", async () => {
  const d = new Desk(await openDb(), "t1");
  await d.read(CONGESTION);
  assert.equal((await d.run()).totals.dispute, SAMPLE_TOTALS.dispute);
  await assert.rejects(d.apply("  "), DeskError);
  assert.equal((await d.apply("Reviewer")).after, AFTER_CONGESTION_NOTICE);
});

test("a vague notice proposes nothing", async () => {
  const d = new Desk(await openDb(), "t2");
  assert.equal((await d.read("Some customers may see delays next week.")).proposal, null);
  await assert.rejects(d.apply("Reviewer"), DeskError);
});

test("letter checks", async () => {
  const res = sample();
  assert.equal(checkLetter("We dispute $3,640 and also $77.", res)[0], false);
  assert.equal(checkLetter("We dispute $3,640 for ZZZU1000008.", res)[0], false);
  assert.equal(checkLetter("We dispute this invoice.", res)[0], false);
  const d = new Desk(await openDb(), "t3");
  assert.equal((await d.draft()).checksPassed, true);
});

test("send needs a draft and a person and holds review lines", async () => {
  const d = new Desk(await openDb(), "t4");
  await assert.rejects(d.send("Reviewer"), DeskError);
  await d.draft();
  await assert.rejects(d.send(""), DeskError);
  assert.deepEqual((await d.send("Reviewer")).heldForReview, ["L9"]);
  await assert.rejects(d.send("Reviewer"), DeskError);
});

test("a tampered log is detected", async () => {
  const db = await openDb();
  const d = new Desk(db, "t5");
  await d.draft();
  await d.send("Reviewer");
  assert.equal(await d.verifyChain(), true);
  await db.query("update audit_log set detail = 'changed' where sid = 't5' and n = 1");
  assert.equal(await d.verifyChain(), false);
});
