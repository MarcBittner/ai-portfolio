import { diffLines, hunks, undo } from "./diff";
import type { Report } from "./gate";

const MAX_HUNKS = 6;

export interface Repair {
  code: string;
  report: Report;
  undone: string[];
}

/** Finds the smallest part of a change to take back so that no rule breaks. Needs no model. */
export async function undoRepair(base: string, code: string, run: (code: string) => Promise<Report>): Promise<Repair | null> {
  const lines = diffLines(base, code);
  const parts = hunks(lines);
  if (!parts.length || parts.length > MAX_HUNKS) return null;
  const choices = Array.from({ length: 2 ** parts.length - 1 }, (_, i) => parts.filter((_, bit) => (i + 1) & (1 << bit)));
  choices.sort((x, y) => x.length - y.length);
  let clean: Repair | null = null;
  for (const choice of choices) {
    const attempt = undo(lines, choice);
    const report = await run(attempt);
    const undone = choice.map(([from, to]) => lines.slice(from, to).filter((l) => l.kind === "add").map((l) => l.text.trim()).join(" ") || "a deleted line");
    if (report.verdict === "ship") return { code: attempt, report, undone };
    if (!clean && report.verdict === "unproven") clean = { code: attempt, report, undone };
  }
  return clean;
}
