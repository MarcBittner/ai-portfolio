import test from "node:test";
import assert from "node:assert/strict";
import { Desk } from "../src/router";
import { issue } from "../src/auth";

const as = (u: string, now = Date.now()) => `Bearer ${issue(u, now)}`;
function call(d: Desk, method: string, path: string, user: string, body?: unknown, headers: Record<string, string> = {}) {
  return d.handle({ method, path, query: {}, headers: { authorization: as(user), ...headers }, body });
}
const move = (d: Desk, id: string, user: string, body: unknown) => call(d, "POST", `/api/jobs/${id}/transition`, user, body);

test("no token, no data", () => {
  const d = new Desk();
  assert.equal(d.handle({ method: "GET", path: "/api/jobs", query: {}, headers: {}, body: undefined }).status, 401);
});

test("an expired token is refused", () => {
  const d = new Desk();
  const old = Date.now() - 16 * 60 * 1000;
  assert.equal(d.handle({ method: "GET", path: "/api/jobs", query: {}, headers: { authorization: as("mia.member", old) }, body: undefined }).status, 401);
});

test("a vague request is held for scoping, a clear one is ready", () => {
  const d = new Desk();
  const vague = call(d, "POST", "/api/jobs", "mia.member", { category: "other", member: "M2400", address: "20 Cedar Rd", note: "" });
  const clear = call(d, "POST", "/api/jobs", "mia.member", { category: "plumbing", member: "M2400", address: "20 Cedar Rd", note: "Toilet runs constantly." });
  assert.equal((vague.body as { status: string }).status, "needs_scoping");
  assert.equal((clear.body as { status: string }).status, "ready");
});

test("a held job cannot be assigned until it is scoped with an estimate", () => {
  const d = new Desk();
  assert.equal(move(d, "J-1002", "dan.dispatch", { to: "assigned", handyman: "hal.handy" }).status, 409);
  assert.equal(move(d, "J-1002", "dan.dispatch", { to: "ready" }).status, 422);
  assert.equal(move(d, "J-1002", "dan.dispatch", { to: "ready", estimateHours: 2 }).status, 200);
});

test("jobs over the visit limit need an ops lead", () => {
  const d = new Desk();
  assert.equal(move(d, "J-1003", "dan.dispatch", { to: "assigned", handyman: "hal.handy" }).status, 422);
  assert.equal(move(d, "J-1003", "olive.ops", { to: "assigned", handyman: "hal.handy" }).status, 200);
});

test("a handyman is capped at three active jobs", () => {
  const d = new Desk();
  assert.equal(move(d, "J-1001", "dan.dispatch", { to: "assigned", handyman: "hank.handy" }).status, 200);
  const extra = call(d, "POST", "/api/jobs", "mia.member", { category: "plumbing", member: "M2400", address: "20 Cedar Rd", note: "Shower head leaks badly." }).body as { id: string };
  move(d, extra.id, "dan.dispatch", { to: "ready", estimateHours: 1 });
  const r = move(d, extra.id, "dan.dispatch", { to: "assigned", handyman: "hank.handy" });
  assert.equal(r.status, 409);
});

test("only the owner starts or closes, and closing needs a note", () => {
  const d = new Desk();
  assert.equal(move(d, "J-1005", "hal.handy", { to: "done", why: "looks fine to me" }).status, 403);
  assert.equal(move(d, "J-1005", "hank.handy", { to: "done" }).status, 422);
  assert.equal(move(d, "J-1005", "hank.handy", { to: "done", why: "Two coats, cleaned up." }).status, 200);
  assert.equal(move(d, "J-1005", "hank.handy", { to: "in_progress" }).status, 409);
});

test("reassigning needs a reason and keeps the history", () => {
  const d = new Desk();
  assert.equal(move(d, "J-1004", "dan.dispatch", { to: "assigned", handyman: "hal.handy" }).status, 422);
  const r = move(d, "J-1004", "dan.dispatch", { to: "assigned", handyman: "hal.handy", why: "Hal is closer" });
  assert.equal((r.body as { owner: string }).owner, "hal.handy");
  assert.equal(d.jobs.get("J-1004")!.history.length, 2);
});

test("a repeated Idempotency-Key creates one job, a changed body under the same key is refused", () => {
  const d = new Desk();
  const body = { category: "plumbing", member: "M2500", address: "1 Main St", note: "Sink is clogged." };
  const a = call(d, "POST", "/api/jobs", "mia.member", body, { "idempotency-key": "k1" });
  const b = call(d, "POST", "/api/jobs", "mia.member", body, { "idempotency-key": "k1" });
  assert.equal(a.status, 201);
  assert.equal(b.status, 200);
  assert.equal((b.body as { id: string }).id, (a.body as { id: string }).id);
  assert.equal(d.jobs.size, 7);
  assert.equal(call(d, "POST", "/api/jobs", "mia.member", { ...body, address: "2 Main St" }, { "idempotency-key": "k1" }).status, 422);
});

test("a handyman sees only their own jobs and the ready queue", () => {
  const d = new Desk();
  const ids = (call(d, "GET", "/api/jobs", "hal.handy").body as { id: string }[]).map((j) => j.id);
  assert.deepEqual(ids, ["J-1001", "J-1003", "J-1006"]);
});

test("reset restores the seed data", () => {
  const d = new Desk();
  move(d, "J-1005", "hank.handy", { to: "done", why: "Two coats, cleaned up." });
  d.handle({ method: "POST", path: "/api/reset", query: {}, headers: {}, body: undefined });
  assert.equal(d.jobs.get("J-1005")!.status, "in_progress");
  assert.equal(d.trace.filter((t) => t.path !== "/api/reset").length, 0);
});
