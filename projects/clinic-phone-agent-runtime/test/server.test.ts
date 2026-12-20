import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { WebSocket } from "ws";
import { DEMO_AUTH_TOKEN, sign, toForm, validate } from "../src/twilio.ts";
import { AuditLog } from "../src/audit.ts";
import { redact } from "../src/redact.ts";
import { runLoad } from "../src/api.ts";

const PORT = 20000 + Math.floor(Math.random() * 20000);
const B = `http://[::1]:${PORT}`;
const sid = "servertest-" + PORT;
let child: ChildProcess;

before(async () => {
  child = spawn(process.execPath, ["src/server.ts"], { env: { ...process.env, PORT: String(PORT), SPEECH_CHUNK_MS: "40" }, stdio: "ignore" });
  for (let i = 0; i < 50; i++) {
    try {
      if ((await fetch(`http://127.0.0.1:${PORT}/health`)).ok) return;
    } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error("server did not start");
});
after(() => child.kill());

const H = `http://127.0.0.1:${PORT}`;
const post = async (p: string, b: object = {}) => (await fetch(H + p, { method: "POST", body: JSON.stringify({ sid, ...b }) })).json() as Promise<any>;

test("twilio signature: valid passes, edited body fails, wrong token fails", () => {
  const url = "https://x.example/twilio/sms?w=abc12345";
  const f = { From: "+14155550142", Body: "hi", MessageSid: "SM1" };
  const sig = sign(DEMO_AUTH_TOKEN, url, f);
  assert.ok(validate(DEMO_AUTH_TOKEN, url, f, sig));
  assert.ok(!validate(DEMO_AUTH_TOKEN, url, { ...f, Body: "hi!" }, sig));
  assert.ok(!validate("other", url, f, sig));
  assert.ok(!validate(DEMO_AUTH_TOKEN, url, f, undefined));
});

test("real HTTP webhook: signed accepted, tampered 403, retry replays without a new turn", async () => {
  const w = "hooktest-0001";
  const url = `${H}/twilio/sms?w=${w}`;
  const form = { From: "+14155550142", To: "+14155550100", Body: "Hi, can I book Biscuit for shots?", MessageSid: "SMtest1" };
  const headers = { "x-forwarded-proto": "http", "content-type": "application/x-www-form-urlencoded", "x-twilio-signature": sign(DEMO_AUTH_TOKEN, url, form) };
  const ok = await fetch(url, { method: "POST", headers, body: toForm(form) });
  const xml = await ok.text();
  assert.equal(ok.status, 200);
  assert.match(xml, /<Message>.*Biscuit.*<\/Message>/);
  const bad = await fetch(url, { method: "POST", headers, body: toForm({ ...form, Body: "edited" }) });
  assert.equal(bad.status, 403);
  const again = await fetch(url, { method: "POST", headers, body: toForm(form) });
  assert.equal(again.headers.get("x-idempotent-replay"), "true");
  assert.equal(await again.text(), xml);
  const st = await (await fetch(`${H}/api/state?sid=${w}`)).json() as any;
  assert.equal(st.audit.tail.filter((e: any) => e.action === "twilio.rejected").length, 1);
});

test("graphql: stats, filters, and schema validation errors", async () => {
  const a = await post("/api/graphql", { query: "{ stats { total byOutcome { outcome count } } calls(outcome: \"escalated\", limit: 2) { id outcome } }" });
  assert.ok(a.data.stats.total >= 160);
  assert.ok(a.data.calls.every((c: any) => c.outcome === "escalated"));
  const b = await post("/api/graphql", { query: "{ calls { callerPhone } }" });
  assert.match(b.errors[0].message, /Cannot query field "callerPhone"/);
});

test("audit chain verifies, then fails at the edited entry", async () => {
  await post("/api/session", { channel: "sms", from: "+14155550142" });
  const s1 = await (await fetch(`${H}/api/state?sid=${sid}`)).json() as any;
  assert.ok(s1.audit.verify.ok);
  const t = await post("/api/audit/tamper", { seq: 1 });
  assert.equal(t.tampered, 1);
  const s2 = await (await fetch(`${H}/api/state?sid=${sid}`)).json() as any;
  assert.equal(s2.audit.verify.ok, false);
  assert.equal(s2.audit.verify.brokenAt, 1);
});

test("websocket call: streams speech, and a caller turn mid-speech cancels it", async () => {
  const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws?sid=ws-test-0001`);
  const msgs: any[] = [];
  ws.on("message", (d) => msgs.push(JSON.parse(String(d))));
  await new Promise((r) => ws.on("open", r));
  const until = async (f: () => boolean) => { for (let i = 0; i < 100 && !f(); i++) await new Promise((r) => setTimeout(r, 50)); assert.ok(f(), "condition not reached"); };
  ws.send(JSON.stringify({ type: "start", channel: "voice", from: "+14155550142" }));
  await until(() => msgs.some((m) => m.type === "spoke"));
  const base = msgs.filter((m) => m.type === "say").length;
  ws.send(JSON.stringify({ type: "turn", text: "Hi, I need to bring Biscuit in for his shots" }));
  await until(() => msgs.filter((m) => m.type === "say").length >= base + 5);
  ws.send(JSON.stringify({ type: "turn", text: "the second one" }));
  await until(() => msgs.filter((m) => m.type === "result").length === 2);
  const barge = msgs.find((m) => m.type === "barge");
  assert.ok(barge && barge.spoken < barge.total);
  const second = msgs.filter((m) => m.type === "result")[1].result;
  assert.equal(second.outcome, "booked");
  assert.ok(second.spans.some((s: any) => s.name === "barge-in"));
  ws.close();
});

test("audit log and redaction units", () => {
  const log = new AuditLog();
  for (let i = 0; i < 5; i++) log.append("a", "x", "c1", ["phone"], String(i));
  assert.ok(log.verify().ok);
  log.tamper(3);
  assert.equal(log.verify().brokenAt, 3);
  assert.deepEqual(redact("ssn 123-45-6789 mail a@b.co").found.sort(), ["email", "ssn"]);
});

test("load run: a lower line limit refuses calls, never double-books, and finishes", async () => {
  const r = await runLoad({ calls: 60, limit: 6, spreadMs: 300 });
  assert.ok(!("busy" in r));
  if ("busy" in r) return;
  assert.ok(r.rejected > 0);
  assert.equal(r.completed + r.rejected, 60);
  assert.equal(r.duplicateBookings, 0);
  assert.ok(r.peakLive <= 6);
});
