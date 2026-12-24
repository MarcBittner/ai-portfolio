import { describe, expect, it } from "vitest";
import { add, clock, likelyTime, move, readSaved, report, sinceStart, span, without, type Result, type Step } from "./lib";

const step = (node: string, back: number, done: Step["done"] = null) => ({ node, back, done }) as Step;

describe("window clock", () => {
  it("crosses midnight both ways", () => {
    expect(clock("23:00", 90 * 60)).toBe("00:30");
    expect(sinceStart("23:00", "00:30")).toBe(90);
    expect(sinceStart("01:00", "02:10")).toBe(70);
  });
  it("writes short spans", () => expect([span(45), span(300), span(1050)]).toEqual(["45 s", "5 min", "17.5 min"]));
});

describe("reporting during the window", () => {
  const plan = [step("a", 750, "back"), step("b", 1500), step("c", 2250), step("d", 3000)];
  it("fills in the nodes before the one reported, once", () => {
    expect(report([{ node: "a", event: "back" }], plan, "c", "lost", 60)).toEqual([
      { node: "a", event: "back" }, { node: "b", event: "back" }, { node: "c", event: "lost", at: 60 }]);
  });
  it("adds nothing before a node that returns", () => {
    expect(report([{ node: "a", event: "lost", at: 30 }], plan, "a", "returned", 50)).toHaveLength(2);
  });
  it("suggests a time after the plan", () => {
    const result = { plan, now: 4200 } as Result;
    expect(likelyTime("01:00", result, "b", "lost")).toBe("01:45");
    expect(likelyTime("01:00", result, "a", "returned")).toBe("02:30");
  });
});

describe("the state kept in the tab", () => {
  it("comes back whole or not at all", () => {
    const good = { site: null, window: { start: "01:00", agreed: {}, order: [] }, changes: [], log: [] };
    expect(readSaved(JSON.stringify(good))).toEqual(good);
    for (const bad of [null, "", "{", "3", "{}", '{"window":{}}', JSON.stringify({ ...good, changes: 1 })]) expect(readSaved(bad)).toBeNull();
  });
});

describe("changes", () => {
  it("adds a fix once, however often it is pressed", () => {
    const fix = { label: "x", ops: [{ op: "scale" }] };
    expect(add(add([], fix), fix)).toEqual([fix]);
  });
  it("moves a node and stops at the ends", () => {
    expect(move(["a", "b", "c"], "c", -1)).toEqual(["a", "c", "b"]);
    expect(move(["a", "b"], "a", -1)).toEqual(["a", "b"]);
  });
  it("a typed agreement replaces the one a change made", () => {
    const changes = [{ label: "x", ops: [{ op: "budget", name: "n/a" }, { op: "agree", id: "n/a" }] }, { label: "y", ops: [{ op: "agree", id: "n/a" }] }];
    expect(without(changes, (o) => o.op === "agree" && o.id === "n/a")).toEqual([{ label: "x", ops: [{ op: "budget", name: "n/a" }] }]);
  });
});
