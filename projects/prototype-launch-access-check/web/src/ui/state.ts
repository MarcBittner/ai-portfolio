import type { RunResult } from "../engine/run";
import type { Repair } from "../engine/repair";
import { SAMPLE_AGREEMENT, SAMPLE_SQL } from "../engine/sample";
import type { Agreement } from "../engine/types";

export type RepairSource = "none" | "quick" | "written" | "edited";
export interface Saved {
  name: string;
  sql: string;
  agreement: Agreement | null;
  autoGrant: boolean;
  live: boolean;
  repair: string;
  repairSource: RepairSource;
  /** The agreement the repair was written from. */
  repairFor: string;
  /** What the written repair changes, kept so that a reload still shows it. */
  written: Repair | null;
  answered: string[];
}

export const SAMPLE: Saved = {
  name: "Lesson planner pilot", sql: SAMPLE_SQL, agreement: SAMPLE_AGREEMENT, autoGrant: true, live: false, repair: "", repairSource: "none", repairFor: "", written: null, answered: [],
};
const KEY = "launch-access-check-1";

/** Kept in this browser tab only, so a reload does not lose pasted SQL. */
export function restore(): Saved {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Saved | null;
    if (s && typeof s.sql === "string" && typeof s.repair === "string" && Array.isArray(s.answered)) return { ...SAMPLE, ...s };
  } catch { /* storage is off or holds something else: start with the sample */ }
  return SAMPLE;
}
export function keep(s: Saved) {
  try {
    if (s === SAMPLE) sessionStorage.removeItem(KEY);
    else sessionStorage.setItem(KEY, JSON.stringify(s));
  } catch { /* storage is off or full: the page still works until a reload */ }
}

export const untouched = (s: Saved) =>
  s.sql === SAMPLE_SQL && s.autoGrant && !s.repair && JSON.stringify(s.agreement) === JSON.stringify(SAMPLE_AGREEMENT);

export interface Run { base: RunResult | null; after: RunResult | null; ms: number; bundled: boolean }
