import { expect, test } from "vitest";
import type { Review, Step } from "./types";
import { columns, edgePath, layout, NODE, onPath, usd, verdict } from "./view";

const step = (id: string, kind: Step["kind"], from: string[] = []): Step =>
  ({ id, kind, from, what: id, title: id, known: true, fallback: "", must_have: false, outside_text: false });

const looped = [step("ask", "read"), step("mem", "memory", ["think"]), step("think", "model", ["ask", "mem"]),
  step("page", "read", ["think"]), step("plan", "model", ["page"]), step("early", "act", ["think"]), step("out", "reply", ["plan"])];

test("a memory loop still gives columns, and every result sits in the last one", () => {
  expect(columns(looped)).toEqual([["ask", "mem"], ["think"], ["page"], ["plan"], ["early", "out"]]);
});

test("no two boxes overlap and all fit the drawing", () => {
  const { boxes, width, height } = layout(looped);
  const all = [...boxes.values()];
  for (const a of all) {
    expect(a.x + NODE.w).toBeLessThanOrEqual(width);
    expect(a.y + NODE.h).toBeLessThanOrEqual(height);
    for (const b of all) if (a !== b) expect(a.x === b.x && Math.abs(a.y - b.y) < NODE.h).toBe(false);
  }
  expect(edgePath(boxes.get("think")!, boxes.get("mem")!, height)).toContain("L");
});

test("a path marks only its own edges", () => {
  expect(onPath(["ask", "think", "early"], "ask", "think")).toBe(true);
  expect(onPath(["ask", "think", "early"], "ask", "early")).toBe(false);
});

test("the verdict says why", () => {
  const base = { findings: [], placed: [], over: [] } as unknown as Review;
  expect(verdict({ ...base, state: "ready" }).line).toBe("It has no open path and needs no control.");
  expect(verdict({ ...base, state: "over", over: ["p95_ms"] }).line).toContain("slowest path");
  expect(verdict({ ...base, state: "blocked", findings: [{ title: "X can leak" }] as Review["findings"] }).line).toBe("1 open path. X can leak.");
  expect(usd(-6000)).toBe("-$6,000");
});
