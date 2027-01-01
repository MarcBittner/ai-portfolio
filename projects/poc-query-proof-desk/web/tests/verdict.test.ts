import { expect, it } from "vitest";
import { loadDb } from "../src/engine/data";
import { parse, printQuery } from "../src/engine/lang";
import { prove } from "../src/engine/proof";
import { findFix } from "../src/engine/repair";
import { SAMPLE_CSVS, SAMPLE_DATE, SCENARIOS, type Case, type Trigger } from "../src/engine/samples";
import { judge, proofSheet } from "../src/engine/verdict";
import { runWorkflow } from "../src/engine/workflow";

const db = loadDb(SAMPLE_CSVS).db!;
const s = SCENARIOS[0];
const all = (text: string, cases: Case[], trigger: Trigger) => {
  const q = parse(text);
  const proof = prove(q, db, SAMPLE_DATE, cases);
  const run = runWorkflow(q, db, SAMPLE_DATE, trigger);
  return { proof, run, verdict: judge(proof, run, s) };
};
const answered = [...s.cases, { personId: "E04", expect: true, why: "Yes." }];

it("walks from not ready to ready along the guided path", () => {
  expect(all(s.query, s.cases, "every-day").verdict.blockers.map((b) => b.kind)).toEqual(["query", "query", "ask", "workflow", "workflow"]);
  const fixed = findFix(parse(s.query), db, SAMPLE_DATE, answered).query;
  expect(all(fixed, answered, "every-day").verdict.blockers.map((b) => b.kind)).toEqual(["workflow", "workflow"]);
  expect(all(fixed, answered, "on-join").verdict.blockers.map((b) => b.kind)).toEqual(["workflow"]);
  expect(all(fixed, answered, "on-join-undo").verdict).toEqual({ ready: true, blockers: [] });
});

it("does not call a query proven without people on both sides", () => {
  const one = [{ personId: "E14", expect: false, why: "" }];
  expect(all("SELECT name FROM employees WHERE status = 'LEAVE' AND status = 'ACTIVE'", one, "on-join-undo").verdict.blockers.map((b) => b.kind)).toEqual(["cases"]);
});

it("marks the sheet as a draft until the verdict is ready", () => {
  const draft = all(s.query, s.cases, "every-day");
  expect(proofSheet(s.ask, s.query, SAMPLE_DATE, "every-day", s, draft.proof, draft.run, draft.verdict)).toMatch(/^DRAFT, NOT READY/);
  const fixed = printQuery(parse(findFix(parse(s.query), db, SAMPLE_DATE, answered).query));
  const done = all(fixed, answered, "on-join-undo");
  const sheet = proofSheet(s.ask, fixed, SAMPLE_DATE, "on-join-undo", s, done.proof, done.run, done.verdict);
  expect(sheet).toMatch(/^PROOF SHEET/);
  expect(sheet).toContain("11 of 11 right");
  expect(sheet).toContain("7 x Put card on hold, 1 x Lift card hold");
});
