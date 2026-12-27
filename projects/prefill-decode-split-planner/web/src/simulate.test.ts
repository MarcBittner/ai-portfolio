import { expect, test } from "vitest";
import { GPUS, promptStep, stepCost, transferSeconds, type Server } from "./hardware";
import { preset } from "./models";
import { capacity, compare, decide, drill, gain, settle, takeApart, type Answer, type Fleet } from "./plan";
import { simulate, span, type Layout, type Links } from "./simulate";
import { draw, WORKLOADS, type Request } from "./traffic";

const llama: Server = { model: preset("Llama-3.3-70B"), gpu: GPUS[0], gpus: 4, weights: "fp8", computeShare: 0.5, memoryShare: 0.6 };
const deepseek: Server = { model: preset("DeepSeek-V3"), gpu: GPUS[1], gpus: 8, weights: "fp8", computeShare: 0.5, memoryShare: 0.6 };
const fast: Links = { gbit: 400, streamed: false };
const lax = { ttft: 1e9, tpot: 1e9 };
const together = (servers: number, chunk = 1024): Layout => ({ kind: "together", servers, chunk });
const split = (prefill: number, decode: number): Layout => ({ kind: "split", prefill, decode });
const once = { length: { seconds: 0.5, warmUp: 0 } };
const single: Request[] = [{ at: 0, prompt: 2048, cached: 0, output: 3 }];
const decode = (context: number) => stepCost(llama, { prompt: 0, promptLooks: 0, promptPast: 0, decodes: 1, context }).seconds;

test("one request on one server, by hand", () => {
  // Two steps of 1,024 prompt tokens, then two decode steps over 2,048 and 2,049 tokens.
  const second = { prompt: 1024, promptLooks: 1024 * (1024 + 512), promptPast: 1024, decodes: 0, context: 0 };
  const first = stepCost(llama, promptStep(1024)).seconds + stepCost(llama, second).seconds;
  const r = simulate(llama, together(1), fast, single, 1, lax, once).requests[0];
  expect(r.first).toBeCloseTo(first, 9);
  expect(r.finish).toBeCloseTo(first + decode(2048) + decode(2049), 9);
  expect([r.queued, r.moved]).toEqual([expect.closeTo(0, 9), 0]);
});

test("one request on a split pair waits for its KV cache", () => {
  const prefill = stepCost(llama, promptStep(2048)).seconds;
  const move = transferSeconds(llama.model, 2048, 1600) + 0.003;
  const r = simulate(llama, split(1, 1), fast, single, 1, lax, once).requests[0];
  expect(r.first).toBeCloseTo(prefill + move, 9);
  expect(r.moved).toBeCloseTo(move, 9);
  // Layer by layer, only the last of 80 layers is left when the prompt is done.
  const s = simulate(llama, split(1, 1), { gbit: 400, streamed: true }, single, 1, lax, once).requests[0];
  expect(s.first).toBeCloseTo(prefill + transferSeconds(llama.model, 2048, 1600) / 80 + 0.003, 9);
});

test("a cached prefix saves prefill but is still moved in full", () => {
  const cached = [{ ...single[0], cached: 2000 }];
  const r = simulate(llama, split(1, 1), fast, cached, 1, lax, once).requests[0];
  expect(r.prefilled).toBeCloseTo(stepCost(llama, { ...promptStep(48, 2000) }).seconds, 9);
  expect(r.moved).toBeCloseTo(transferSeconds(llama.model, 2048, 1600) + 0.003, 9);
});

test("a prompt in the same step makes a running answer wait; split servers do not", () => {
  const two: Request[] = [{ at: 0, prompt: 100, cached: 0, output: 200 }, { at: 0.3, prompt: 60_000, cached: 0, output: 2 }];
  const run = (l: Layout) => simulate(llama, l, fast, two, 1, lax, { length: { seconds: 1, warmUp: 0 } });
  const pace = (l: Layout) => { const r = run(l).requests[0]; return (r.finish - r.first) / 199; };
  expect(run(together(1, 8192)).interference).toBeGreaterThan(1);
  expect(run(split(1, 1)).interference).toBe(0);
  expect(pace(together(1, 8192))).toBeGreaterThan(1.5 * pace(split(1, 1)));
});

test("no layout serves more prompt tokens than its servers can compute", () => {
  const chat = WORKLOADS[0], fleet: Fleet = { server: llama, servers: 8, links: fast, limits: { ttft: 1, tpot: 0.04 } };
  const trace = draw(chat, 400);
  const tokens = trace.reduce((s, r) => s + r.prompt, 0) / trace.length;
  const peak = (8 * 8192) / stepCost(llama, promptStep(8192)).compute;
  expect(capacity(fleet, together(8), trace).rate * tokens).toBeLessThan(peak);
});

const failure = { at: 12, down: 30, keepCopy: false };
test.each([
  ["together", together(4), "prefill" as const, false],
  ["split, prefill dies", split(2, 2), "prefill" as const, false],
  ["split, decode dies", split(2, 2), "decode" as const, false],
  ["split, decode dies, copies kept", split(2, 2), "decode" as const, true],
  ["split, only prefill server dies", split(1, 3), "prefill" as const, false],
  ["split, only decode server dies", split(3, 1), "decode" as const, true],
])("each request still gets its whole answer: %s", (_, layout, role, keepCopy) => {
  const trace = draw(WORKLOADS[0], 300, 7);
  const run = simulate(llama, layout, fast, trace, 8, lax, { failure: { ...failure, role, keepCopy }, length: { seconds: 60, warmUp: 0 } });
  const calm = simulate(llama, layout, fast, trace, 8, lax, { length: { seconds: 60, warmUp: 0 } });
  expect(run.requests.length).toBe(calm.requests.length);
  expect(run.requests.length).toBeGreaterThan(400);
  for (const r of run.requests) {
    expect(r.finish).toBeGreaterThanOrEqual(r.first);
    expect(r.first).toBeGreaterThan(r.arrive);
    expect(r.queued).toBeGreaterThan(-1e-6);
  }
  expect(run.requests.some((r) => r.hit)).toBe(true);
  expect(calm.requests.every((r) => !r.hit && r.pause === 0)).toBe(true);
});

test("kept copies save most of the repeated prefill", () => {
  const trace = draw(WORKLOADS[1], 300, 7);
  const lost = (keepCopy: boolean) => simulate(deepseek, split(4, 4), fast, trace, 10, lax,
    { failure: { role: "decode", at: 20, down: 30, keepCopy }, length: { seconds: 60, warmUp: 0 } });
  expect(lost(true).recomputedTokens).toBeLessThan(lost(false).recomputedTokens / 5);
  expect(lost(true).requests.some((r) => r.hit === "sent again")).toBe(true);
});

test("the advice turns with the KV size and with the network", () => {
  const docs = WORKLOADS[1], trace = draw(docs, 300);
  const limits = { ttft: docs.ttftMs / 1000, tpot: docs.tpotMs / 1000 };
  const answer = (server: Server, gbit: number) => gain(compare({ server, servers: 8, links: { gbit, streamed: true }, limits }, trace));
  expect(answer(deepseek, 400)).toBeGreaterThan(10); // 70 KB a token
  expect(answer(llama, 25)).toBeLessThan(-20); // 328 KB a token over a slow network
});

test("a split must win by the margin on each trace", () => {
  const a = (s: number, t: number): Answer => ({ split: { layout: split(1, 1), rate: s }, together: { layout: together(2), rate: t } });
  expect(decide([a(12, 10), a(13, 10), a(11.5, 10)], 10).choice).toBe("split");
  expect(decide([a(12, 10), a(13, 10), a(10.5, 10)], 10).choice).toBe("together");
  expect(decide([a(0, 0)], 10).choice).toBe("neither");
  expect(decide([a(5, 0)], 10).choice).toBe("split");
});

test("prefill is bound by arithmetic and decode by memory, and a dead server is felt", () => {
  const w = WORKLOADS[1], trace = draw(w, 300);
  const fleet: Fleet = { server: deepseek, servers: 8, links: fast, limits: { ttft: 6, tpot: 0.04 } };
  const b = takeApart(fleet, split(6, 2), trace, 15);
  expect(b.waited).toBe(0);
  expect(b.prefillBound.memory).toBeLessThan(0.05);
  expect(b.prefillBound.compute).toBeGreaterThan(0.6);
  expect(b.decodeBound.memory).toBeGreaterThan(0.7);
  const d = drill(fleet, split(6, 2), trace, 15, "x", "decode", 30, false);
  expect(d.hit).toBeGreaterThan(0);
  expect(d.pause).toBeGreaterThan(0);
});

test("one mix of servers must serve all traces, not a new one for each", () => {
  const w = WORKLOADS[2], traces = [1, 3].map((seed) => draw(w, 400, seed));
  const fleet: Fleet = { server: deepseek, servers: 8, links: { gbit: 25, streamed: true }, limits: { ttft: 3, tpot: 0.04 } };
  expect(new Set(traces.map((t) => JSON.stringify(compare(fleet, t).split.layout))).size).toBeGreaterThan(1);
  const answers = settle(fleet, traces);
  for (const kind of ["split", "together"] as const) expect(new Set(answers.map((a) => JSON.stringify(a[kind].layout))).size).toBe(1);
}, 60_000);

test("the whole of a long log is played, with the warm-up on top", () => {
  // Calm for 1,900 requests, then a flood: a run that stops early would miss it.
  const log: Request[] = Array.from({ length: 2000 }, (_, i) => ({ at: i < 1900 ? i : 1900 + (i - 1900) / 1000, prompt: 1000, cached: 0, output: 10 }));
  const limits = { ttft: 1, tpot: 0.04 }, { seconds, warmUp } = span(log, 20, limits);
  expect((seconds - warmUp) * 20).toBeGreaterThanOrEqual(log[log.length - 1].at);
  expect(simulate(llama, together(4), fast, log, 20, limits).requests.length).toBeGreaterThanOrEqual(1990);
});
