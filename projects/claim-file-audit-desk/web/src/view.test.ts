import { expect, test } from "vitest";
import type { FileRow } from "./types";
import { filterFiles, pct, timer } from "./view";

test("timer says how far a file is from its stage limit", () => {
  expect(timer({ stage: 3, stage_days: 14, sla_days: 10 })).toBe("4 days over");
  expect(timer({ stage: 3, stage_days: 10, sla_days: 10 })).toBe("Due today");
  expect(timer({ stage: 7, stage_days: 90, sla_days: 0 })).toBe("Closed");
});

test("filters and missing numbers", () => {
  const files = [{ overdue: true, passed: 2, total: 2 }, { overdue: false, passed: 1, total: 2 }] as FileRow[];
  expect(filterFiles(files, "late")).toEqual([files[0]]);
  expect(filterFiles(files, "failing")).toEqual([files[1]]);
  expect(pct(null)).toBe("-");
});
