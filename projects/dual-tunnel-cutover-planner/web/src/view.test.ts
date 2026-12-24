import { describe, expect, it } from "vitest";
import type { Analysis, Package, Segment, Step } from "./types";
import { clip, failStep, fixLabel, later, planLanes, refusal, runbook, tone, within } from "./view";

const seg = (from: number, to: number, paths: number): Segment => ({ from, to, paths, leak: false, why: "", clock: `t${from}` });
const step = (id: string, at: number, paths: number): Step => ({
  id, device: id, part: null, title: "Move", layer: "outer", clock: `t${at}`, at, paths: { A: paths },
  dark: [], reduced: [], paste: ["change it"], prove: ["show it"], keep: ["confirm it"], expect: ["B: suite"], back: "revert",
});

describe("timeline", () => {
  it("names an outage that falls after the drawn clock", () => {
    const lane = { site: "A", segments: [seg(0, 400, 2), seg(400, 900, 0)] };
    expect(clip(lane.segments, 360)).toEqual([seg(0, 360, 2)]);
    expect(later([lane], 360)).toEqual([{ site: "A", clock: "t400", paths: 0 }]);
  });

  it("draws a planned dip and its recovery", () => {
    const a = { sites: [{ site: "A", full: 2, need: 1 }], plan: { steps: [step("x", 15, 1), step("y", 30, 1), step("z", 45, 2)] } };
    const [lane] = planLanes(a as unknown as Analysis, 60);
    expect(lane.segments.map((s) => [s.from, s.to, s.paths])).toEqual([[0, 15, 2], [15, 45, 1], [45, 60, 2]]);
  });

  it("puts an exposed layer above everything else", () => {
    expect([tone(2, 2), tone(1, 2), tone(0, 2), tone(1, 2, true)]).toEqual(["up", "less", "dark", "leak"]);
  });
});

describe("rehearsal", () => {
  it("adds up over several failures", () => {
    const steps = [step("a", 0, 2), step("b", 15, 2), step("c", 30, 2)];
    const one = failStep({ devices: [], changes: [] } as unknown as Package, steps, "b");
    expect(one.run).toEqual({ done: ["a"], failed: ["b"] });
    expect(failStep(one, [steps[2], step("d", 45, 2)], "d").run).toEqual({ done: ["a", "c"], failed: ["b", "d"] });
  });
});

it("the runbook asks for the proof before it says how to keep the change", () => {
  const a = { verdict: { call: "GO", text: "ok" }, window_end: "0200Z", plan: { steps: [step("a", 0, 2)], fits: 1, held: [] } };
  const text = runbook(a as unknown as Analysis);
  const at = ["change it", "show it", "B: suite", "Keep it only if", "confirm it"].map((x) => text.indexOf(x));
  expect(at.every((x, i) => x > (i ? at[i - 1] : 0))).toBe(true);
});

it("a refused field is named after the gateway it belongs to", () => {
  const p = { devices: [{ name: "EAST-OUT" }, { name: "" }], changes: [{ id: "C01" }] };
  expect(refusal(p, [{ loc: ["body", "devices", 0, "site"], msg: "String should have at least 1 character" }])).toBe("EAST-OUT, site: must not be empty.");
  expect(refusal({ package: p }, [{ loc: ["body", "package", "devices", 1, "name"], msg: "String should have at least 1 character" }])).toBe("Gateway 2, name: must not be empty.");
  expect(refusal(p, [{ loc: ["body", "changes", 0, "text"], msg: "String should have at most 50000 characters" }])).toBe("Change C01, text: too long, at most 50000 characters.");
});

it("the fix button counts what it will fix", () => {
  expect([fixLabel(3), fixLabel(1)]).toEqual(["Apply all 3 fixes", "Apply the fix"]);
});

it("a number outside its limits is brought back inside", () => {
  expect([within("48", 1, 24, 4), within("0", 1, 24, 4), within("", 1, 24, 4), within("7", 1, 24, 4)]).toEqual([24, 1, 4, 7]);
});

it("the runbook marks where the window closes", () => {
  const a = { verdict: { call: "GO", text: "ok" }, window_end: "0200Z", plan: { steps: [step("a", 0, 2), step("b", 15, 2)], fits: 1, held: [] } };
  const text = runbook(a as unknown as Analysis);
  expect(text.indexOf("STEP 1")).toBeLessThan(text.indexOf("WINDOW CLOSES 0200Z"));
  expect(text.indexOf("WINDOW CLOSES 0200Z")).toBeLessThan(text.indexOf("STEP 2"));
});
