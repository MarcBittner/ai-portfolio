import { expect, test } from "vitest";
import type { Job, Review } from "./types";
import { agreement, lineMarks, loadLine, times, verdict } from "./view";

const job = (j: object) => ({ effects: [{}], findings: [], scenarios: [], not_read: [], ...j }) as unknown as Job;
const finding = (severity: string, line = 1) => ({ severity, line, title: "T", text: "X." });

test("the verdict names the first reason to stop", () => {
  const r = { verdict: "stop", jobs: [job({ findings: [finding("fix"), finding("stop")] })] } as unknown as Review;
  expect(verdict(r)).toEqual({ title: "Do not merge", text: "T. X." });
});

test("a job without effects is not called safe", () => {
  expect(verdict({ verdict: "go", jobs: [job({ effects: [] })], brief: "" }).title).toBe("Nothing found to check");
});

test("a line shows its worst finding", () => {
  const r = { jobs: [job({ findings: [finding("note", 4), finding("stop", 4), finding("fix", 9)] })] } as unknown as Review;
  expect([...lineMarks(r)]).toEqual([[4, "stop"], [9, "fix"]]);
});

test("agreement counts rows, and skips jobs that were not run", () => {
  const jobs = [job({ scenarios: [{ counts: [1] }] }), job({ scenarios: [{ counts: [2, 1] }, { counts: [1, 1] }] })];
  expect(agreement(jobs, [null, [[2, 1], [1, 2]]])).toEqual({ same: 1, rows: 2 });
});

test("words", () => {
  expect([0, 1, 2, 3].map(times)).toEqual(["never", "once", "twice", "3 times"]);
  expect(loadLine({ items: 600, waiting: 600, loops: true, queries: 1801, calls: 600, ms: 111602, timeout: 60 } as never)).toBe(
    "Estimate. 600 orders in one run: 600 outside calls and 1,801 queries, about 111.6 s. The job may take 60 s.",
  );
});

test("a run that skips orders says so", () => {
  expect(loadLine({ items: 300, waiting: 600, loops: true, queries: 606, calls: 300, ms: 55212, timeout: 60 } as never)).toContain("300 of 600 orders in one run, the rest is skipped");
});

test("code that was not fully read is not called safe", () => {
  const r = { verdict: "unread", jobs: [job({ not_read: ["line 5: switch"] })], brief: "" } as unknown as Review;
  expect(verdict(r).title).toBe("Not fully read, so not cleared");
  expect(verdict(r).text).toContain("line 5: switch");
});
