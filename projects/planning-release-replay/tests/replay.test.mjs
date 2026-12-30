import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { after, before, test } from "node:test";
import { attribute, generate, parseCase, replay } from "../dist/harness.js";

const port = 18000 + (process.pid % 2000);
const base = `http://127.0.0.1:${port}`;
const ALL = ["mapping", "elimination", "rate", "rounding", "price"];
let server;
let data;

const post = (body) => fetch(`${base}/api/run`, { method: "POST", body });
const run = async (changes, cases) => (await post(JSON.stringify({ changes, cases }))).json();
const failing = async (changes, suite) => (await replay(data, run, changes, generate(data, suite))).outcomes.filter((o) => o.differences.length);

before(async () => {
  server = spawn("python3", ["-m", "server"], { env: { ...process.env, PORT: String(port) }, stdio: "ignore" });
  for (let i = 0; i < 100; i++) {
    try {
      data = await (await fetch(`${base}/api/data`)).json();
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 100));
    }
  }
  throw new Error("server did not start");
});
after(() => server.kill());

test("the current engine matches the reference on every generated case", async () => {
  assert.equal(generate(data, "full").length, 36);
  assert.deepEqual(await failing([], "full"), []);
});

test("each change is caught by the generated suite", async () => {
  for (const change of ALL) assert.ok((await failing([change], "full")).length > 0, change);
});

test("the smoke test catches two changes and misses three", async () => {
  const bad = (await failing(ALL, "smoke")).map((o) => o.case);
  assert.deepEqual(Object.keys(await attribute(data, run, ALL, bad)), ["mapping", "elimination"]);
});

test("rounding each share loses the pool total", async () => {
  const bad = await failing(["rounding"], "full");
  assert.ok(bad.every((o) => o.differences.every((d) => Math.abs(d.got - d.expected) === 1)));
});

test("an added case is checked for shape and may not carry an answer", () => {
  assert.equal(typeof parseCase(data, '{"customer":"parts","rule":"plan","month":"2026-08"}'), "object");
  assert.match(parseCase(data, '{"customer":"parts","rule":"plan","month":"2026-08","expected":1}'), /field "expected"/);
  assert.match(parseCase(data, '{"customer":"x","rule":"plan","month":"2026-08"}'), /field "customer"/);
  assert.match(parseCase(data, "nope"), /field "case"/);
});

test("the server names the field of a wrong request", async () => {
  for (const [body, field] of [["{", "body"], ['{"changes":["x"],"cases":[]}', "changes"], ['{"changes":[],"cases":[{"customer":"foods","rule":"revenue","month":"1999-01"}]}', "month"]]) {
    const res = await post(body);
    assert.equal(res.status, 400);
    assert.match((await res.json()).error, new RegExp(`field "${field}"`));
  }
});
