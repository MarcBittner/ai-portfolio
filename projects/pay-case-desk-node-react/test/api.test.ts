import { test } from "node:test";
import assert from "node:assert/strict";
import { Desk } from "../src/router";
import { issue } from "../src/auth";
import { handler } from "../src/lambda";

const as = (user: string, now = Date.now()) => ({ authorization: `Bearer ${issue(user, now)}` });
const call = (d: Desk, method: string, path: string, user?: string, body?: unknown, extra: Record<string, string> = {}) =>
  d.handle({ method, path, query: {}, headers: { ...(user ? as(user) : {}), ...extra }, body });

test("no token, forged token and expired token are all 401", () => {
  const d = new Desk();
  assert.equal(call(d, "GET", "/api/cases").status, 401);
  assert.equal(d.handle({ method: "GET", path: "/api/cases", query: {}, headers: { authorization: as("ana.clerk").authorization + "x" }, body: undefined }).status, 401);
  const old = Date.now() - 16 * 60 * 1000;
  assert.equal(d.handle({ method: "GET", path: "/api/cases", query: {}, headers: as("ana.clerk", old), body: undefined }).status, 401);
});

test("a repeated Idempotency-Key creates one case, a changed body under the same key is refused", () => {
  const d = new Desk();
  const body = { kind: "pay_correction", employee: "E1500", amount: 40, note: "typo" };
  const a = call(d, "POST", "/api/cases", "ana.clerk", body, { "idempotency-key": "k1" });
  const b = call(d, "POST", "/api/cases", "ana.clerk", body, { "idempotency-key": "k1" });
  assert.equal(a.status, 201);
  assert.equal(b.status, 200);
  assert.equal((b.body as { id: string }).id, (a.body as { id: string }).id);
  assert.equal(d.cases.size, 5);
  assert.equal(call(d, "POST", "/api/cases", "ana.clerk", { ...body, amount: 41 }, { "idempotency-key": "k1" }).status, 422);
});

test("input is validated", () => {
  const d = new Desk();
  assert.equal(call(d, "POST", "/api/cases", "ana.clerk", { kind: "x", employee: "E1500", amount: 1 }).status, 422);
  assert.equal(call(d, "POST", "/api/cases", "ana.clerk", { kind: "retro_pay", employee: "bob", amount: 1 }).status, 422);
  assert.equal(call(d, "POST", "/api/cases", "ana.clerk", { kind: "retro_pay", employee: "E1500", amount: -5 }).status, 422);
});

test("approval rules: supervisor limit, security route, own cases, state machine", () => {
  const d = new Desk();
  const go = (id: string, user: string, to: string) => call(d, "POST", `/api/cases/${id}/transition`, user, { to });
  assert.equal(go("C-1001", "ana.clerk", "in_review").status, 403);
  assert.equal(go("C-1001", "sam.super", "approved").status, 409);
  assert.equal(go("C-1002", "sam.super", "approved").status, 422);
  assert.equal(go("C-1002", "sam.super", "needs_security").status, 200);
  assert.equal(go("C-1002", "sam.super", "approved").status, 403);
  assert.equal(go("C-1002", "rae.sec", "approved").status, 200);
  assert.equal(go("C-1002", "rae.sec", "rejected").status, 409);
  assert.equal(go("C-1003", "sam.super", "approved").status, 422);
  const own = call(d, "POST", "/api/cases", "sam.super", { kind: "pay_correction", employee: "E1600", amount: 10 }).body as { id: string };
  assert.equal(go(own.id, "sam.super", "in_review").status, 403);
  assert.equal(go(own.id, "sam.super", "rejected").status, 403);
});

test("the trace records who called what, including refusals", () => {
  const d = new Desk();
  call(d, "GET", "/api/cases");
  call(d, "POST", "/api/cases/C-1001/transition", "ana.clerk", { to: "in_review" });
  assert.deepEqual(d.trace.map((t) => [t.user, t.status]), [["ana.clerk", 403], ["anonymous", 401]]);
  assert.equal(d.trace[0].note, "needs a supervisor");
});

test("the Lambda entry point serves the same routes", async () => {
  const t = await handler({ requestContext: { http: { method: "POST", path: "/api/token" } }, body: JSON.stringify({ user: "ana.clerk" }) });
  assert.equal(t.statusCode, 200);
  const token = JSON.parse(t.body).token;
  const r = await handler({ requestContext: { http: { method: "GET", path: "/api/cases" } }, headers: { Authorization: `Bearer ${token}` }, queryStringParameters: { status: "in_review" } });
  assert.equal(r.statusCode, 200);
  assert.equal(JSON.parse(r.body).length, 2);
});
