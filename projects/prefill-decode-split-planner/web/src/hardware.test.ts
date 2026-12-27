import { expect, test } from "vitest";
import { BadMeasurement, fit, GPUS, kvRoom, PROBE_DECODE, PROBE_PROMPT, promptStep, stepCost, transferSeconds, type Server } from "./hardware";
import { preset } from "./models";

const llama: Server = { model: preset("Llama-3.3-70B"), gpu: GPUS[0], gpus: 4, weights: "fp8", computeShare: 0.5, memoryShare: 0.6 };
const one = (context: number, decodes = 1) => ({ prompt: 0, promptLooks: 0, promptPast: 0, decodes, context });

test("a single token takes as long as reading the weights once", () => {
  // 70.6 GB in fp8 over 4 * 3.35 TB/s * 0.6 = 8.04 TB/s: 8.77 ms, no context
  const c = stepCost(llama, one(0));
  expect(c.memory * 1000).toBeCloseTo(8.77, 1);
  expect(c.compute).toBe(0);
});

test("a prompt is bound by arithmetic", () => {
  // 2 * 70.55e9 * 2048 = 2.89e14 operations over 4 * 1979e12 * 0.5 = 3.958e15 a second: 73.0 ms
  // attention: 2 * 80 layers * 16384 * 2048 * 1024 = 5.5e12 over 1.978e15: 2.8 ms
  const c = stepCost(llama, promptStep(2048));
  expect(c.compute * 1000).toBeCloseTo(73.0 + 2.8, 0);
  expect(c.memory).toBe(0);
});

test("adding requests to a decode step is nearly free, adding context is not", () => {
  const alone = stepCost(llama, one(0)).seconds;
  expect(stepCost(llama, one(0, 16)).seconds / alone).toBeLessThan(1.1);
  // 100,000 tokens of context: 32.8 GB more to read, 4.08 ms
  expect((stepCost(llama, one(100_000)).seconds - alone) * 1000).toBeCloseTo(4.08, 1);
});

test("moving a KV cache, by hand", () => {
  // 10,000 tokens * 327,680 bytes * 8 bit = 26.2 Gbit over 100 Gbit/s
  expect(transferSeconds(llama.model, 10_000, 100)).toBeCloseTo(0.262, 3);
});

test("KV room is what the weights leave over", () => {
  // 4 * 80 GB * 0.9 = 288 GB, less 70.55 GB, over 327,680 bytes
  expect(kvRoom(llama) / 1000).toBeCloseTo(663.6, 0);
  expect(kvRoom({ ...llama, gpus: 1, weights: "bf16" })).toBeLessThan(0);
});

test("fitting makes the formula hit the reader's two measurements", () => {
  const fitted = fit(llama, { promptRate: 15_000, decodeMs: 20 });
  expect(2048 / stepCost(fitted, PROBE_PROMPT).seconds).toBeCloseTo(15_000, -2);
  expect(stepCost(fitted, PROBE_DECODE).seconds * 1000).toBeCloseTo(20, 1);
  expect(() => fit(llama, { decodeMs: 2 })).toThrow(BadMeasurement);
  expect(() => fit(llama, { promptRate: 5 })).toThrow("50 times slower");
});
