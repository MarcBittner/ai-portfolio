import type { Report } from "./hunt";
import type { TestResult } from "./samples";
import type { Case } from "./types";

export type Request = { hunt: boolean; code: string; tables: string; sample: string; seed: number; kept: Case[] };
export type Reply =
  | { type: "tests"; results: TestResult[] | null }
  | { type: "progress"; sheets: number }
  | { type: "report"; report: Report }
  | { type: "problem"; where: "rule" | "tables" | "hunt"; message: string }
  | { type: "done" };

export const SHEETS = 1000;
