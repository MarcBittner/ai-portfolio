import { expect, test } from "vitest";
import type { Job, Review } from "./types";
import { agreement, lineMarks, loadLine, times, verdict } from "./view";

const job = (j: object) => ({ effects: [{}], findings: [], scenarios: [], ...j }) as unknown as Job;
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
  expect(loadLine({ items: 600, loops: true, queries: 1801, calls: 600, ms: 111602, timeout: 60 } as never)).toBe(
    "600 orders in one run: 600 outside calls and 1,801 queries, about 111.6 s. The job may take 60 s.",
  );
});
