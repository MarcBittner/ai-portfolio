import type { Condition, DocketFile } from "./types";

export const dollars = (n: number) => `$${n.toLocaleString("en-US")}`;

export function shortDate(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export const STATUS_TEXT: Record<Condition["status"], string> = {
  cleared: "Cleared", accepted: "Accepted by reviewer", review: "Review", missing: "Not received",
};

export function reason(file: DocketFile): string {
  const bad = file.conditions.find((c) => c.status === "review");
  if (bad) return bad.checks.find((x) => !x.ok)?.problem ?? "";
  const missing = file.conditions.filter((c) => c.status === "missing").map((c) => c.label.toLowerCase());
  return missing.length ? `Needs ${missing.join(", ")}` : "All conditions cleared";
}
