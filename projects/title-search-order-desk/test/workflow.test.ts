import { TestWorkflowEnvironment } from "@temporalio/testing";
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { pool } from "../src/db.ts";
import { start } from "../src/server.ts";

const PORT = 20_000 + Math.floor(Math.random() * 20_000);
const base = `http://127.0.0.1:${PORT}`;
let env: TestWorkflowEnvironment;
let app: Awaited<ReturnType<typeof start>>;

before(async () => {
  env = await TestWorkflowEnvironment.createLocal();
  app = await start({ port: PORT, temporal: env.address });
});

after(async () => {
  await app.stop();
  await env.teardown();
  await pool.end();
});

const post = async (path: string, body: unknown) => {
  const res = await fetch(base + path, { method: "POST", body: JSON.stringify(body) });
  return { status: res.status, body: (await res.json()) as any };
};

async function until(id: string, status: string): Promise<any> {
  let last = "";
  for (let i = 0; i < 200; i++) {
    const d = (await (await fetch(`${base}/api/orders/${id}`)).json()) as any;
    last = d.order.status;
    if (last === status) return d;
    await new Promise((ok) => setTimeout(ok, 150));
  }
  assert.fail(`order stayed "${last}", expected "${status}"`);
}

const open = async (scenario: string) => (await post("/api/orders", { scenario })).body.id as string;

test("a clean order is delivered with three normalised records", async () => {
  const d = await until(await open("clean"), "delivered");
  assert.equal(d.payloads.filter((p: any) => p.doc).length, 3);
  assert.equal(d.correlations[0].status, "matched");
  assert.ok(d.history.includes("signal recorderArrived"));
});

test("exceptions wait for the examiner", async () => {
  const id = await open("open-mortgage");
  const d = await until(id, "examiner review");
  assert.equal(d.order.exceptions.length, 3);
  assert.equal((await post(`/api/orders/${id}/decision`, { action: "clear" })).status, 202);
  await until(id, "delivered");
});

test("a 503 from the tax system is retried by Temporal", async () => {
  const d = await until(await open("slow-tax"), "delivered");
  assert.ok(d.history.some((h: string) => h === "fetchTax took 3 attempts"), d.history.join("\n"));
});

test("a repeated callback is counted and ignored", async () => {
  const id = await open("duplicate-callback");
  await until(id, "delivered");
  await new Promise((ok) => setTimeout(ok, 500));
  const d = await until(id, "delivered");
  assert.equal(d.correlations[0].duplicates, 1);
});

test("a malformed payload is held until the recorder resends", async () => {
  const id = await open("bad-payload");
  await until(id, "payload held");
  await post(`/api/orders/${id}/decision`, { action: "resend" });
  await until(id, "delivered");
});

test("a silent recorder trips the durable timer", async () => {
  const id = await open("silent-recorder");
  const d = await until(id, "recorder late");
  assert.ok(d.notices.some((n: any) => n.channel === "sms" && n.status === "failed"));
  await post(`/api/orders/${id}/decision`, { action: "resend" });
  await until(id, "delivered");
});

test("a rejected delivery voids the invoice", async () => {
  const id = await open("lender-rejects");
  await until(id, "rolled back");
  const desk = (await (await fetch(`${base}/api/desk`)).json()) as any;
  assert.equal(desk.invoices.find((i: any) => i.order_id === id).status, "void");
});

test("cached payloads cannot be rewritten", async () => {
  await assert.rejects(pool.query("UPDATE vendor_payloads SET body = ''"), /immutable/);
});

test("containment search uses the GIN index", async () => {
  const r = (await (await fetch(`${base}/api/search?q=judgment`)).json()) as any;
  assert.ok(r.matches > 0);
  assert.match(r.plan.join(" "), /records_doc_gin/);
});

test("a callback nobody asked for is refused", async () => {
  const res = await fetch(`${base}/callbacks/recorder`, {
    method: "POST",
    body: "<Envelope><Body><IndexResult><ReplyCorrelation>corr-none</ReplyCorrelation></IndexResult></Body></Envelope>",
  });
  assert.equal(res.status, 409);
});
