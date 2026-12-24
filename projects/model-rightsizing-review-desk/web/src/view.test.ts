import { expect, test } from "vitest";
import file from "../../src/rightsizing/sample.json";
import type { Advice, Answer, Review } from "./types";
import { changes, faults, step, emptyResult, saveResult, scale, toProduct } from "./view";

const sample = file as unknown as Review;
const answer = (cost: number | null, advice: Partial<Advice>[]) =>
  ({ problem: cost === null ? { text: "", cures: [] } : null, plans: [{}, {}, { cost }], advice }) as unknown as Answer;

test("an edit is explained by cost and by who moved", () => {
  const a = answer(900, [{ id: "x", option: "1", choice: "Wait", gpus: 0 }, { id: "y", option: "2", choice: "B", gpus: 4, gpu: "H100" }]);
  const b = answer(100, [{ id: "x", option: "3", choice: "A", gpus: 2 }, { id: "y", option: "2", choice: "B", gpus: 6, gpu: "H100" }]);
  const c = changes("t", a, b, { x: "Ex", y: "Why" });
  expect(c.cost).toBe("Weekly cost $900 → $100.");
  expect(c.moves).toEqual(["Ex starts on A", "Why: 4 → 6 H100"]);
  expect(changes("t", a, answer(null, []), {}).cost).toBe("No plan fits any more.");
  expect(changes("t", answer(null, []), a, {}).moves).toEqual([]);
});

test("a saved result replaces the old one for the same model, format and context", () => {
  const p = sample.products[0];
  const { groups, guardrail } = emptyResult(p);
  expect(groups.map((g) => g.name)).toContain("Spanish");
  const next = saveResult(p, p.setups[3], groups, guardrail);
  expect(next.results).toHaveLength(p.results.length);
  expect(next.results.find((r) => r.precision === "int4")!.groups[0].passed).toBe(0);
  expect(p.results.find((r) => r.precision === "int4")!.groups[0].passed).toBeGreaterThan(0);
});

test("a pasted request becomes a launch with every load-tested setup and no proof", () => {
  const fields = { peak_rps: 3, prompt: 1900, prompt_p95: 4200, output: 240, first_word_ms: 2500, gap_ms: 45, asked: 12, value_per_week: 21154 };
  const n = { name: "Card dispute assistant!", owner: "", model: "core-32b", tier: 1 as const, data: "customer" as const, fields };
  const p = toProduct(sample, { ...n, name: "Card disputes" });
  expect(p.id).toBe("card-disputes-2");
  expect(p.setups.map((s) => s.precision)).toEqual(["fp16", "fp8", "int4"]);
  expect(p.setups[0].context).toBe(8000);
  expect(p.results).toEqual([]);
});

test("a move names only what changes", () => {
  expect(step("Core 32B, 16-bit, H100, 8,000 context, rented", "Core 32B, 8-bit, H100, 8,000 context")).toBe("now 8-bit, back on your own GPUs");
  expect(step("A, x", "Wait")).toBe("waits");
  expect(faults(["ready", "worse", "unclear", "untested"])).toBe("1 fail a test, 2 not proven");
});

test("the change plot always shows zero", () => {
  const x = scale([-9, -4]);
  expect(x(-9)).toBeGreaterThan(0);
  expect(x(0)).toBeLessThan(100);
  expect(x(-4)).toBeLessThan(x(0));
});
