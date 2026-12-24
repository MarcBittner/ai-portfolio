import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, beforeEach, test } from "node:test";
import { connect, seed } from "../src/db.ts";
import { createApp } from "../src/server.ts";
import { MAX_ATTEMPTS, backoffMs, nextStep, runDue } from "../src/workflow.ts";

const pool = connect();
const server = createApp(pool);
let base = "";

before(async () => {
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
beforeEach(() => seed(pool));
after(async () => {
  server.close();
  await pool.end();
});

const get = async (path: string) => (await fetch(base + path)).json() as Promise<any>;
const post = async (path: string, body: object = {}) => {
  const r = await fetch(base + path, { method: "POST", body: JSON.stringify(body) });
  return { status: r.status, body: (await r.json()) as any };
};
const expert = async (id: number) => (await get("/api/board")).experts.find((e: any) => e.id === id);
const act = async (id: number, action: string, extra: object = {}) =>
  post(`/api/experts/${id}/${action}`, { version: (await expert(id)).version, ...extra });
const drain = async () => {
  for (let i = 0; i < 5; i++) await runDue(pool, 0);
};

test("steps advance in order and back off exponentially", () => {
  assert.equal(nextStep("contract"), "payout");
  assert.equal(nextStep("active"), "active");
  assert.deepEqual([1, 2, 3].map((n) => backoffMs(n, 100)), [100, 200, 400]);
});

test("a lost reply is retried without creating a second contract", async () => {
  await drain();
  const h = await get("/api/experts/106");
  const contract = h.records.filter((r: any) => r.step === "contract");
  assert.equal(contract.length, 1);
  assert.equal(contract[0].requests, 2);
  assert.ok(h.events.some((e: any) => e.message.includes("nothing was created twice")));
});

test("payments outage: retries stop after the limit, then one bulk retry recovers all", async () => {
  assert.equal((await post("/api/retry-step", { step: "payout" })).body.retried, 3);
  await drain();
  const still = await expert(104);
  assert.equal(still.state, "failed");
  assert.match(still.problem, new RegExp(`after ${MAX_ATTEMPTS} tries`));
  await post("/api/payments", { up: true });
  await post("/api/retry-step", { step: "payout" });
  await drain();
  for (const id of [104, 203, 302]) assert.equal((await expert(id)).state, "active");
});

test("a name mismatch stays failed until the name is corrected", async () => {
  await act(103, "retry");
  await drain();
  assert.equal((await expert(103)).state, "failed");
  assert.equal((await act(103, "fix-name", { legalName: "Maria Gonzalez Ruiz" })).status, 200);
  await drain();
  assert.equal((await expert(103)).state, "waiting");
});

test("review needs a reason and moves the expert into the workflow", async () => {
  assert.equal((await act(105, "review", { decision: "approve", note: "" })).status, 422);
  assert.equal((await act(105, "review", { decision: "approve", note: "Strong written sample" })).status, 200);
  await drain();
  assert.equal((await expert(105)).step, "contract");
});

test("a signature moves the expert on, and reminders are limited", async () => {
  assert.equal((await act(202, "remind")).status, 200);
  assert.equal((await act(202, "remind")).status, 409);
  await act(202, "sign");
  await drain();
  assert.equal((await expert(202)).step, "payout");
});

test("a stale version is refused and two workers never run one step twice", async () => {
  const version = (await expert(103)).version;
  await act(103, "retry");
  assert.equal((await post("/api/experts/103/retry", { version })).status, 409);
  await seed(pool);
  await post("/api/payments", { up: true });
  await post("/api/retry-step", { step: "payout" });
  await Promise.all([runDue(pool, 0), runDue(pool, 0), runDue(pool, 0)]);
  await drain();
  const r = await pool.query("select requests from vendor_records where step = 'payout'");
  assert.ok(r.rows.length >= 3);
  assert.ok(r.rows.every((x) => x.requests === 1));
});

test("bad input is rejected", async () => {
  assert.equal((await fetch(base + "/api/experts/103/retry", { method: "POST", body: "nope" })).status, 400);
  assert.equal((await post("/api/experts/999/retry", { version: 1 })).status, 404);
  assert.equal((await get("/health")).status, "ok");
});
