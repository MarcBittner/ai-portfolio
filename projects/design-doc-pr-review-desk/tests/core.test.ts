import test from "node:test";
import assert from "node:assert/strict";
import { seedPrs } from "../src/data.ts";
import { reviewPr, verdict } from "../src/review.ts";
import { createApp } from "../src/app.ts";

const get = (id: number) => seedPrs().find((p) => p.id === id)!;

test("risky change is flagged with teaching text and blocked", () => {
  const { findings, process } = reviewPr(get(101));
  const rules = findings.map((f) => f.rule);
  for (const r of ["sql-interpolation", "log-personal-data", "unvalidated-body", "todo-left", "fetch-no-await"]) assert.ok(rules.includes(r), r);
  assert.ok(findings.every((f) => f.teach.length > 20));
  assert.ok(process.includes("No test file in this change."));
  assert.equal(verdict(findings, process), "request-changes");
});

test("change without a design doc is stopped on process", () => {
  const { findings, process } = reviewPr(get(102));
  assert.equal(findings.length, 0);
  assert.ok(process.some((p) => p.startsWith("No design doc")));
});

test("clean, tested change is approved", () => {
  const { findings, process } = reviewPr(get(103));
  assert.equal(verdict(findings, process), "approve");
});

test("api: comment validation and doc acceptance", async () => {
  const server = createApp("/nonexistent").listen(0);
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  const post = (u: string, b?: unknown) => fetch(base + u, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(b ?? {}) });
  try {
    assert.equal((await post("/api/prs/101/comments", { file: "server/routes/reminders.ts", line: 99, body: "x" })).status, 400);
    assert.equal((await post("/api/prs/101/comments", { file: "server/routes/reminders.ts", line: 5, body: "Use a parameter here." })).status, 201);
    const detail = await (await fetch(base + "/api/prs/101")).json();
    assert.equal(detail.comments.length, 1);
    assert.equal((await post("/api/docs/DD-11/accept")).status, 409);
    assert.equal((await fetch(base + "/api/prs/999")).status, 404);
  } finally { server.close(); }
});
