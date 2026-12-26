import { describe, expect, it } from "vitest";
import type { Gpu, Report } from "./api";
import { cellState, nextStep, parsePromise, promiseField, sectionOf, sections, windowOf } from "./view";

const gpu: Gpu = {
  gpu: 4, nic: "mlx5_2", ceiling: 8.75, captured_ceiling: 8.75, held_by: "path", measured: 8.1, fit: "explained",
  shares: { storage: 25, wire: 24.5, nic_slot: 14.4, path: 8.75 },
};

describe("path table", () => {
  it("tells the layer that holds a GPU from one that is hidden behind it", () => {
    expect(cellState(gpu, "path", 22.9)).toBe("holds");
    expect(cellState(gpu, "nic_slot", 22.9)).toBe("low");
    expect(cellState(gpu, "wire", 22.9)).toBe("ok");
    expect(cellState(gpu, "path", 8)).toBe("limit");
    expect(cellState(gpu, "gpu_slot", 22.9)).toBe("ok");
  });
});

describe("capture", () => {
  const all = sections("##> a\none\ntwo\n##> b\nthree");
  it("finds the section and keeps the line numbers of the file", () => {
    expect(all.map((s) => [s.head, s.start, s.lines.length])).toEqual([["a", 2, 2], ["b", 5, 1]]);
    expect(sectionOf(all, 3)).toBe(0);
    expect(sectionOf(all, 5)).toBe(1);
  });
  it("cuts a long section around the wanted line", () => {
    const long = { head: "x", start: 10, lines: Array.from({ length: 1000 }, (_, i) => `${i}`) };
    const w = windowOf(long, 710);
    expect(w.lines).toHaveLength(400);
    expect(w.lines).toContain("700");
    expect(windowOf(long, 1009).lines.at(-1)).toBe("999");
  });
});

it("reads a promise the way people type it", () => {
  expect(parsePromise("22,5")).toBe(22.5);
  for (const bad of ["", " ", "abc", "-1", "0", "1e9"]) expect(parsePromise(bad)).toBeNull();
});

it("does not touch the promise while someone types it", () => {
  expect(promiseField("22.", 22, true)).toBe("22.");
  expect(promiseField("", 2, true)).toBe("");
  expect(promiseField("", 24, false)).toBe("24");
  expect(promiseField("abc", 24, false)).toBe("24");
  expect(promiseField("22", 23, false)).toBe("23");
});

it("names a next step that is there", () => {
  const r = { assumed: [], signable: false, reachable: true, plan: [], changes: [], promise: 22, best_promise: 23.5 } as unknown as Report;
  expect(nextStep(r, "own")).not.toContain("first fix");
  expect(nextStep({ ...r, reachable: false, promise: 24 }, "run3")).toContain("23.5");
  expect(nextStep({ ...r, signable: true }, "own")).toBe("Press Sign the design.");
});
