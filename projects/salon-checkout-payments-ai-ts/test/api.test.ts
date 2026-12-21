import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app";
import { Register } from "../src/payments";
import { Governor } from "../src/ai";

async function withApp(fn: (call: (m: string, p: string, b?: unknown) => Promise<{ status: number; body: any }>) => Promise<void>) {
  const server = createApp(new Register(), new Governor(2400, undefined), "/nonexistent");
  await new Promise<void>((r) => server.listen(0, r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    await fn(async (m, p, b) => {
      const r = await fetch(base + p, { method: m, body: b ? JSON.stringify(b) : undefined });
      return { status: r.status, body: await r.json() };
    });
  } finally { server.close(); }
}

test("full checkout over HTTP: lost response, retry, reconcile, receipt, refund", () =>
  withApp(async (call) => {
    assert.equal((await call("GET", "/health")).status, 200);
    await call("POST", "/api/terminal", { mode: "response_lost" });
    const c = await call("POST", "/api/charge", { key: "a", ticketId: "T-1001", tipCents: 1500 });
    assert.equal(c.body.status, "unknown");
    await call("POST", "/api/charge", { key: "a", ticketId: "T-1001", tipCents: 1500 });
    const rec = await call("POST", "/api/reconcile", { paymentId: c.body.id });
    assert.equal(rec.body.status, "captured");
    const receipt = await call("GET", `/api/receipt?payment=${c.body.id}`);
    assert.equal(receipt.body.totalCents, 11500);
    const rf = await call("POST", "/api/refund", { paymentId: c.body.id, key: "r", cents: 1500 });
    assert.equal(rf.body.refundedCents, 1500);
    const s = await call("GET", "/api/state");
    assert.equal(s.body.books.differenceCents, 0);
    assert.equal(s.body.books.captures, 1);
  }));

test("errors are clean JSON", () =>
  withApp(async (call) => {
    assert.equal((await call("POST", "/api/refund", { paymentId: "nope", key: "x", cents: 1 })).status, 404);
    assert.equal((await call("POST", "/api/ai", { role: "ceo", input: "x" })).status, 400);
    const ai = await call("POST", "/api/ai", { role: "manager", input: "when is it busiest" });
    assert.match(ai.body.text, /16:00/);
  }));
