import { describe, expect, it } from "vitest";
import type { Result } from "./types";
import { cutOff, predicted, span, together } from "./view";

// Two causes: replayed times for none, first only, second only, both.
const r = { factors: [{ alone: 260 }, { alone: 120 }], subsets: [100, 300, 160, 420], slow: { observed: 430 } } as unknown as Result;

describe("predicted", () => {
  it("is the slow build when nothing is fixed", () => expect(predicted(r, new Set())).toBe(430));
  it("removes the ticked cause from the replay", () => {
    expect(predicted(r, new Set([0]))).toBe(170);
    expect(predicted(r, new Set([1]))).toBe(310);
    expect(predicted(r, new Set([0, 1]))).toBe(110);
  });
});

describe("together", () => {
  it("sets the joint saving beside the sum of the single ones", () =>
    expect(together(r, new Set([0, 1]))).toEqual({ saved: 320, apart: 380 }));
});

describe("span", () => {
  it("reads like a build log", () => {
    expect(span(9.4)).toBe("9s");
    expect(span(846)).toBe("14m 06s");
    expect(span(-61)).toBe("-1m 01s");
  });
});

describe("cutOff", () => {
  it("keeps the first seven tenths of the file", () => expect(cutOff("0123456789")).toBe("0123456"));
});
