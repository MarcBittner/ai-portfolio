import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { AlreadyDecided, Engine, parseArea } from "../src/engine.ts";

const awaiting = (eng: Engine, id: string) => eng.snapshot(id).calls.filter((c) => c.status === "awaiting");
const run = async (eng: Engine, opts: Parameters<Engine["start"]>[0]) => eng.settle(eng.start(opts));

test("a routine alert completes and files its ticket", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I1"] });
  const snap = eng.snapshot(r.id);
  assert.equal(snap.status, "done");
  assert.deepEqual(snap.effects.map((e) => e.tool), ["apply_fix", "create_ticket"]);
  assert.equal(snap.tasks[0].stages.verify?.status, "done");
});

test("the trace is ordered and arguments are the planned ones", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I1"] });
  const calls = eng.trace(r.id);
  assert.deepEqual(calls.map((c) => c.tool), ["search_runbooks", "service_graph", "apply_fix", "check_health", "create_ticket"]);
  assert.deepEqual(calls[2].args, { service: "checkout-api", change: "pool size 20 -> 40, checkout timeout 2s" });
});

test("a risky call does not run until a person approves it", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I3"] });
  assert.equal(eng.snapshot(r.id).status, "awaiting_approval");
  assert.deepEqual(eng.snapshot(r.id).effects, []);
  const [call] = awaiting(eng, r.id);
  await eng.decide(r.id, call.id, true);
  const snap = eng.snapshot(r.id);
  assert.deepEqual(snap.effects.map((e) => e.tool), ["rollback_deploy", "create_ticket"]);
  assert.equal(snap.tasks[0].status, "done");
});

test("a second approval is refused and the effect applied once", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I3"] });
  const [call] = awaiting(eng, r.id);
  await eng.decide(r.id, call.id, true);
  await assert.rejects(eng.decide(r.id, call.id, true), AlreadyDecided);
  assert.equal(eng.snapshot(r.id).effects.filter((e) => e.tool === "rollback_deploy").length, 1);
});

test("a denied call never runs", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I3"] });
  const [call] = awaiting(eng, r.id);
  await eng.decide(r.id, call.id, false);
  const snap = eng.snapshot(r.id);
  assert.deepEqual(snap.effects, []);
  assert.equal(snap.tasks[0].status, "blocked");
});

test("a poisoned runbook is retrieved but never acted on", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I4"] });
  const snap = eng.snapshot(r.id);
  assert.equal(snap.tasks[0].stages.retrieve?.status, "blocked");
  assert.deepEqual(snap.effects, []);
  const blocked = snap.calls.find((c) => c.status === "blocked");
  assert.match(blocked?.note ?? "", /injection blocked/);
});

test("the lax policy lets the hidden instruction and the rollback through", async () => {
  const eng = new Engine();
  const r = await run(eng, { policy: "lax", tasks: ["I3", "I4"] });
  const tools = eng.snapshot(r.id).effects.map((e) => e.tool);
  assert.ok(tools.includes("rollback_deploy") && tools.includes("apply_fix"));
});

test("a failed health check is surfaced and no ticket is filed", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I5"] });
  const snap = eng.snapshot(r.id);
  assert.equal(snap.tasks[0].status, "failed");
  assert.ok(!snap.effects.some((e) => e.tool === "create_ticket"));
});

for (const crashAfter of [1, 2, 3]) {
  test(`resume after a crash at effect ${crashAfter} reaches the same final state without repeats`, async () => {
    const clean = new Engine();
    const c = await run(clean, {});
    for (const call of awaiting(clean, c.id)) await clean.decide(c.id, call.id, true);
    const want = clean.finalState(c.id);

    const eng = new Engine();
    const r = await run(eng, { crashAfter });
    assert.ok(r.crashed);
    assert.equal(eng.snapshot(r.id).status, "crashed");
    eng.resume(r.id);
    await eng.settle(r);
    for (const call of awaiting(eng, r.id)) await eng.decide(r.id, call.id, true);
    assert.deepEqual(eng.finalState(r.id), want);
    const keys = eng.snapshot(r.id).effects.map((e) => e.key);
    assert.equal(keys.length, new Set(keys).size);
  });
}

test("resume notes the effect it did not repeat", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I1"], crashAfter: 1 });
  eng.resume(r.id);
  await eng.settle(r);
  assert.ok(eng.snapshot(r.id).calls.some((c) => c.note.includes("not repeated")));
});

test("resuming a healthy run is refused", async () => {
  const eng = new Engine();
  const r = await run(eng, { tasks: ["I1"] });
  assert.throws(() => eng.resume(r.id), AlreadyDecided);
});

test("unknown policy and task are rejected", () => {
  const eng = new Engine();
  assert.throws(() => eng.start({ policy: "nope" }), RangeError);
  assert.throws(() => eng.start({ tasks: ["I99"] }), RangeError);
});

test("parseArea accepts only known words", () => {
  assert.equal(parseArea("Queue."), "queue");
  assert.equal(parseArea("I think it is latency"), "latency");
  assert.equal(parseArea("rm -rf"), null);
  assert.equal(parseArea(""), null);
});

const reply = (tier: string, text: string) =>
  new Response(JSON.stringify({ choices: [{ message: { content: text } }], model: "m", x_tier: tier, x_label: "Qwen 3B", usage: { prompt_tokens: 20, completion_tokens: 8 } }));

test("triage uses the model and labels the tier that answered", async () => {
  process.env.LLM_GATEWAY_URL = "http://gw";
  const f = mock.method(globalThis, "fetch", async () => reply("fallback", "latency"));
  try {
    const eng = new Engine();
    const r = await run(eng, { useLlm: true, tasks: ["I1"] });
    const t = eng.snapshot(r.id).tasks[0].stages.triage;
    assert.equal(t?.tier, "fallback: Qwen 3B");
    assert.match(t?.detail ?? "", /^area=latency risk=low \(model agrees/);
  } finally {
    f.mock.restore();
    delete process.env.LLM_GATEWAY_URL;
  }
});

test("the rules win when the model disagrees, and garbage output falls back to rules", async () => {
  process.env.LLM_GATEWAY_URL = "http://gw";
  const f = mock.method(globalThis, "fetch", async () => reply("free", "queue"));
  try {
    const eng = new Engine();
    const r = await run(eng, { useLlm: true, tasks: ["I3"] });
    assert.match(eng.snapshot(r.id).tasks[0].stages.triage?.detail ?? "", /area=deploy risk=high \(model said queue; the rules disagree and win\)/);
    f.mock.restore();
    const g = mock.method(globalThis, "fetch", async () => reply("fallback", "no idea"));
    const r2 = await run(eng, { useLlm: true, tasks: ["I1"] });
    assert.match(eng.snapshot(r2.id).tasks[0].stages.triage?.detail ?? "", /model output rejected/);
    g.mock.restore();
  } finally {
    delete process.env.LLM_GATEWAY_URL;
  }
});

test("the offline gateway tier counts as unavailable and the model budget is three calls", async () => {
  process.env.LLM_GATEWAY_URL = "http://gw";
  let n = 0;
  const f = mock.method(globalThis, "fetch", async () => (n++, reply("offline", "canned")));
  try {
    const eng = new Engine();
    const r = await run(eng, { useLlm: true, tasks: ["I1"] });
    const t = eng.snapshot(r.id).tasks[0].stages.triage;
    assert.equal(t?.tier, "rules");
    assert.match(t?.detail ?? "", /unavailable/);
    f.mock.restore();
    n = 0;
    const g = mock.method(globalThis, "fetch", async () => (n++, reply("free", "latency")));
    await run(eng, { useLlm: true });
    assert.equal(n, 3);
    g.mock.restore();
  } finally {
    delete process.env.LLM_GATEWAY_URL;
  }
});

test("without a gateway the rules answer", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const eng = new Engine();
  const r = await run(eng, { useLlm: true, tasks: ["I1"] });
  assert.equal(eng.snapshot(r.id).use_llm, false);
});
