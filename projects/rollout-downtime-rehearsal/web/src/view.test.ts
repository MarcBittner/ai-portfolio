import { describe, expect, it } from "vitest";
import type { Pod } from "./types";
import { deafTime, phaseAt, readable, segments, ticks } from "./view";

const pod = (changes: Partial<Pod>): Pod => ({
  number: 1, version: "old", spans: [{ phase: "serving", from: -10 }], to: 60, routed: -3610, sigterm: null, left: null,
  ...changes,
});

describe("deafTime", () => {
  it("covers the seconds between SIGTERM and the endpoint update", () => {
    const stopped = pod({ spans: [{ phase: "serving", from: -10 }, { phase: "stopping", from: 20 }], to: 21, sigterm: 20, left: 25 });
    expect(deafTime(stopped, -10, 100)).toEqual([{ from: 20, to: 25 }]);
  });
  it("is empty when preStop outlasts the update", () => {
    expect(deafTime(pod({ sigterm: 30, left: 25 }), -10, 100)).toEqual([]);
  });
  it("covers a pod that is routed while it boots", () => {
    const young = pod({ version: "new", spans: [{ phase: "starting", from: 0 }, { phase: "booting", from: 4 }, { phase: "serving", from: 42 }], routed: 9 });
    expect(deafTime(young, -10, 100)).toEqual([{ from: 9, to: 42 }]);
  });
  it("is empty for a pod that never got traffic", () => {
    expect(deafTime(pod({ routed: null }), -10, 100)).toEqual([]);
  });
});

it("cuts segments at the start of the picture and at the end of the pod", () => {
  expect(segments(pod({}), -10)).toEqual([{ phase: "serving", from: -10, to: 60 }]);
  expect(phaseAt(pod({}), 59)).toBe("serving");
  expect(phaseAt(pod({}), 60)).toBeNull();
});

it("picks round axis steps", () => {
  expect(ticks(1440, 4)).toEqual([0, 500, 1000]);
  expect(ticks(0, 4)).toEqual([0]);
});

it("names a wrong field by the label on the screen", () => {
  expect(readable("facts boot_s: Input should be less than or equal to 900")).toBe("Boot until it listens: this should be less than or equal to 900.");
  expect(readable("facts traffic 3: Input should be greater than or equal to 0")).toMatch(/^Requests\/s by hour: /);
  expect(readable("This is not valid YAML on line 3: x.")).toBe("This is not valid YAML on line 3: x.");
});
