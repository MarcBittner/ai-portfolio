import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseBpmn } from "../src/bpmn.js";
import { Desk } from "../src/desk.js";
import { graphqlServer } from "../src/graphql.js";

const live = parseBpmn(readFileSync("process/loan-v7.bpmn", "utf8"));
const desk = () => new Desk(structuredClone(live));

test("removing a step with work waiting on it blocks the release until that work is mapped", () => {
  const d = desk();
  const p = d.preview({ kind: "AUTOMATE_INCOME" });
  assert.equal(p.canRelease, false);
  assert.deepEqual(p.rows.filter((r) => r.effect === "STRANDED").map((r) => r.id), ["LN-1001", "LN-1005", "LN-1008"]);
  assert.throws(() => d.release("engineer", { kind: "AUTOMATE_INCOME" }), /BLOCKED/);
  assert.equal(d.process.version, 7);
  assert.deepEqual(d.preview({ kind: "AUTOMATE_INCOME" }, "incomeService").rows.filter((r) => r.effect === "MISSES_NEW_CHECK"), []);
  assert.equal(d.release("engineer", { kind: "AUTOMATE_INCOME" }, "incomeService"), 8);
  assert.equal(d.apps.find((a) => a.id === "LN-1001")!.at, "underwrite");
});

test("a lower limit adds a second approval only to the loans above it", () => {
  const rows = desk().preview({ kind: "SECOND_APPROVAL_LIMIT", limit: 300000 }).rows;
  assert.deepEqual(rows.filter((r) => r.effect === "PATH_CHANGES").map((r) => r.id), ["LN-1001", "LN-1006"]);
});

test("a new check names the applications already past it", () => {
  const rows = desk().preview({ kind: "ADD_FRAUD_SCREEN" }).rows;
  assert.equal(rows.find((r) => r.id === "LN-1003")!.effect, "PATH_CHANGES");
  assert.equal(rows.find((r) => r.id === "LN-1002")!.effect, "MISSES_NEW_CHECK");
});

test("a task is completed only by its own role, and the gateways route it", () => {
  const d = desk();
  assert.throws(() => d.act("underwriter", "LN-1001", true), /belongs to the officer/);
  assert.equal(d.act("officer", "LN-1001", true).at, "underwrite");
  assert.equal(d.act("underwriter", "LN-1002", true).at, "secondApproval");
  assert.equal(d.act("underwriter", "LN-1006", true).at, "funded");
  assert.equal(d.act("applicant", "LN-1007", true).at, "declined");
  assert.throws(() => d.act("applicant", "LN-1002", true), /not one of yours/);
});

test("GraphQL withholds fields by role and refuses oversized queries", async () => {
  const s = await graphqlServer();
  const run = async (role: "engineer" | "underwriter", query: string) => {
    const r = await s.executeOperation({ query }, { contextValue: { desk: desk(), role } });
    assert.equal(r.body.kind, "single");
    return (r.body as { singleResult: { data?: any; errors?: readonly { message: string }[] } }).singleResult;
  };
  const q = "{ applications { id borrower creditScore } }";
  const eng = await run("engineer", q);
  assert.equal(eng.data.applications[0].borrower, null);
  assert.equal(eng.data.applications[0].creditScore, null);
  assert.equal(eng.errors![0]!.message, "hidden from the engineer");
  assert.equal((await run("underwriter", q)).data.applications[0].borrower, "Ada Example");
  const big = `{ ${Array.from({ length: 70 }, (_, i) => `a${i}: version`).join(" ")} }`;
  assert.match((await run("engineer", big)).errors![0]!.message, /too large/);
  await s.stop();
});
