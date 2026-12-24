import { describe, expect, it } from "vitest";
import live from "../../samples/live.ts?raw";
import { changedLines, firstText, longestHold, lookups, PRESETS, readJournal } from "./logic";
import type { Entry, Run } from "./types";

let seq = 0;
const e = (step: string, state: string, data: Entry["data"] = null): Entry => ({ seq: ++seq, step, state, note: "", data, ms: 0 });
const run = (phase: Run["phase"], ...journal: Entry[]): Run => ({ id: "r", phase, reason: "", fault: "none", journal });
const cut = e("cut", "done", { partitions: [["202601", 10], ["202602", 20], ["202603", 30]] });

describe("presets", () => {
  it("each changes the sample, and does nothing the second time", () => {
    for (const p of PRESETS) {
      const once = p.apply(live);
      expect(once, p.label).not.toBe(live);
      expect(p.apply(once), p.label).toBe(once);
    }
  });
  it("marks only the lines that changed", () => {
    expect(changedLines(live, PRESETS[0]!.apply(live)).length).toBe(2);
    expect(changedLines(live, live)).toEqual([]);
  });
});

describe("first text", () => {
  const job = e("job", "start", { from: "old", to: "new" });
  it("opens the sample with a change, and a used table without one", () => {
    expect(firstText({ source: live, version: 1, run: null })).toBe(PRESETS[0]!.apply(live));
    expect(firstText({ source: "old", version: 2, run: run("done", job) })).toBe("old");
  });
  it("keeps the proposal of a stopped rollout after a reload", () => {
    expect(firstText({ source: "old", version: 1, run: run("interrupted", job) })).toBe("new");
  });
});

describe("journal", () => {
  it("shows where a crash stopped the copy", () => {
    const r = readJournal(run("interrupted", e("job", "start"), e("prepare", "done"), cut, e("copy:202601", "done"), e("copy:202602", "start")));
    expect(r.parts.map((p) => p.state)).toEqual(["done", "failed", "waiting"]);
    expect(r.steps.find((s) => s.key === "copy")).toMatchObject({ state: "failed", note: "10 rows, 1 of 3 partitions." });
  });
  it("marks a partition that was copied again", () => {
    const r = readJournal(run("running", cut, e("copy:202601", "start"), e("copy:202601", "start"), e("copy:202601", "done")));
    expect(r.parts[0]).toMatchObject({ state: "done", retried: true });
  });
  it("forgets everything before a restart", () => {
    const r = readJournal(run("running", e("job", "start"), e("prepare", "done"), cut, e("check", "failed"), e("restart", "start"), e("prepare", "start")));
    expect(r.parts).toEqual([]);
    expect(r.steps.map((s) => s.state)).toEqual(["running", "waiting", "waiting", "waiting", "waiting", "waiting"]);
  });
  it("reads the results", () => {
    const l = (read: number) => ({ lookup: { column: "accountId", read, of: 100 } });
    const r = run("done", e("prepare", "done", l(100)), e("cut:held", "done", { ms: 31 }), e("swap:held", "done", { ms: 12 }), e("clean", "done", l(40)));
    expect(lookups(r)?.after.read).toBe(40);
    expect(longestHold(r)).toBe(31);
  });
});
