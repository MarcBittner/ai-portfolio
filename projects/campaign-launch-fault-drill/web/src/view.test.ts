import { describe, expect, it } from "vitest";
import type { Change, Checked, Failure } from "./types";
import { byOwner, changedLines, requests, verdict } from "./view";

const failure = (faults: number): Failure => ({ rule: "twice", step: "offer", faults, title: "", events: [], rest: [] });
const checked = (...f: number[]): Checked => ({ workflow: "W", one: "launch", faults: 2, states: 1234, lanes: [], failures: f.map(failure) });
const change = (owner: string, ours: boolean): Change => ({ owner, ours, ask: `Ask ${owner}.`, why: "It exists twice", drill: ["first", "second"], proof: "exactly one" });

describe("verdict", () => {
  it("counts the ways and says how many need one fault", () => {
    expect(verdict(checked(1, 2, 2)).title).toBe("This launch can break in 3 ways.");
    expect(verdict(checked(1, 2, 2)).detail).toMatch(/^1 of them needs only one fault\. .*1,234 different situations/);
    expect(verdict(checked(1)).detail).toMatch(/^It needs only one fault/);
    expect(verdict(checked(2)).title).toBe("This launch can break in 1 way.");
  });
  it("holds only for the number of faults played", () => {
    expect(verdict(checked())).toMatchObject({ broken: false, title: "This launch holds. No order of up to 2 faults breaks it." });
  });
});

describe("changedLines", () => {
  it("shows a changed line as old and new and leaves the rest", () => {
    expect(changedLines("a\nb: no\nc", "a\nb: yes\nd\nc").map((l) => `${l.is} ${l.line}`)).toEqual(["same a", "old b: no", "new b: yes", "new d", "same c"]);
  });
});

describe("requests", () => {
  it("puts other teams before our own worker and keeps the drill in order", () => {
    const list = [change("Launch worker", true), change("Offers", false), change("Offers", false)];
    expect(byOwner(list).map(([o, c]) => [o, c.length])).toEqual([["Offers", 2], ["Launch worker", 1]]);
    expect(requests("Campaign launch", list)).toMatch(/^Offers: 2 changes for "Campaign launch"\n1\. Ask Offers\.\n {3}Without it: It exists twice\.\n {3}Drill: first\n {10}second\n {3}Then check: exactly one\./);
  });
});
