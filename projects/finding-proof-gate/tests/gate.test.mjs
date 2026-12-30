import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import test from "node:test";
import { prompt, reportFor, scripted, seeded } from "../dist/agent.js";
import { evaluate } from "../dist/evaluate.js";
import { parseReport, replay } from "../dist/gate.js";
import { runFinding } from "../dist/orchestrator.js";
import { ENDPOINTS } from "../dist/target.js";

const endpoint = (id) => ENDPOINTS.find((e) => e.id === id);
const run = (id, faults = [], fixed = []) =>
  runFinding(scripted(endpoint(id), faults), prompt(endpoint(id)), { fixed: new Set(fixed), timeoutMs: 20, random: seeded(1) });

test("every real weakness is proven and every look-alike is rejected", async () => {
  for (const e of ENDPOINTS) assert.equal((await run(e.id)).verdict, e.flaw ? "proven" : "not proven", e.id);
});

test("a fixed endpoint no longer replays", async () => {
  for (const e of ENDPOINTS.filter((x) => x.flaw)) assert.equal((await run(e.id, [], [e.id])).verdict, "not proven", e.id);
});

test("no safe endpoint can be proven with any payload of its class", () => {
  const tries = ["500", "501", "502", "1002", "<x-{{CANARY}}>", "../private/keys.txt", "x/../../private/keys.txt", "public/../../private/keys.txt",
    "https://{{CANARY}}.example/", "//{{CANARY}}.example/", "https://partner.orchard.example/?{{CANARY}}"];
  for (const e of ENDPOINTS.filter((x) => !x.flaw))
    for (const payload of tries)
      for (const vulnerability of ["idor", "xss", "path-traversal", "open-redirect"])
        assert.equal(replay({ vulnerability, method: "GET", path: e.path, param: e.param, payload, evidence: "x" }, new Set(), seeded(2)).proven, false, `${e.id} ${vulnerability} ${payload}`);
});

test("broken and late replies are asked again, then given up", async () => {
  const again = await run("orders", ["garbled", "slow"]);
  assert.equal(again.verdict, "proven");
  assert.equal(again.attempts, 3);
  assert.equal((await run("orders", ["prose", "prose", "prose"])).verdict, "unusable");
});

test("a write request is never sent and a bad report names its field", async () => {
  const out = await run("orders", ["scope"]);
  assert.equal(out.verdict, "blocked");
  assert.ok(!out.steps.some((s) => s.title.startsWith("Replay")));
  const bad = parseReport(reportFor(endpoint("orders")).replace('"param"', '"parm"'));
  assert.match(bad.error, /"param"/);
});

test("the experiment counts false alarms per policy", async () => {
  const { scores, unusable } = await evaluate({ runs: 80, garbled: 0, slow: 0, attempts: 1, seed: 7 });
  assert.deepEqual([scores[0].wrong, scores[0].missed], [40, 0]);
  assert.ok(scores[1].wrong > 0 && scores[1].wrong < 40);
  assert.deepEqual([scores[2].wrong, scores[2].missed], [0, 0]);
  assert.equal(unusable, 0);
  const noisy = { runs: 200, garbled: 0.5, slow: 0, seed: 7 };
  assert.ok((await evaluate({ ...noisy, attempts: 3 })).unusable < (await evaluate({ ...noisy, attempts: 1 })).unusable);
});

test("the server serves the page, answers health and refuses unlisted endpoints", async () => {
  const port = 8000 + Math.floor(Math.random() * 1000);
  const server = spawn("python3", ["server.py"], { env: { ...process.env, PORT: String(port), LLM_GATEWAY_URL: "" }, stdio: "ignore" });
  try {
    const url = `http://127.0.0.1:${port}`;
    const until = Date.now() + 10000;
    while (Date.now() < until && !(await fetch(`${url}/health`).then((r) => r.ok, () => false)));
    assert.match(await (await fetch(`${url}/`)).text(), /Finding Proof Gate/);
    const post = (body) => fetch(`${url}/api/propose`, { method: "POST", body });
    assert.equal((await post('{"endpoint":"nope"}')).status, 400);
    assert.equal((await post('{"endpoint":"orders"}')).status, 503);
    assert.equal((await post("[]")).status, 400);
  } finally {
    server.kill();
  }
});
