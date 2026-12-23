import type { FileRow } from "./types";

export const pct = (n: number | null) => (n === null ? "-" : `${n}%`);

export function timer(f: Pick<FileRow, "stage" | "stage_days" | "sla_days">): string {
  if (f.stage === 7) return "Closed";
  const left = f.sla_days - f.stage_days;
  if (left < 0) return `${-left} day${left === -1 ? "" : "s"} over`;
  return left === 0 ? "Due today" : `${left} day${left === 1 ? "" : "s"} left`;
}

export type Filter = "all" | "late" | "failing";

export function filterFiles<T extends FileRow>(files: T[], filter: Filter): T[] {
  if (filter === "late") return files.filter((f) => f.overdue);
  if (filter === "failing") return files.filter((f) => f.passed < f.total);
  return files;
}
