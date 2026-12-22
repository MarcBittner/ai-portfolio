import type { Row, Totals } from "./api";

export const HARMS: [keyof Totals, string][] = [
  ["wrong_patient", "Wrong patient"],
  ["missed", "Missed match"],
  ["duplicates", "Duplicates"],
  ["lost", "Lost"],
  ["extra_fields", "Extra fields sent"],
  ["exposed", "IDs in logs"],
  ["no_consent", "No consent"],
];

export const OUTCOMES: Record<string, string> = {
  delivered: "Delivered",
  review: "Sent to review",
  denied: "Denied",
  rejected: "Rejected",
  dead_letter: "Held for replay",
  lost: "Lost",
};

export function problem(row: Row): string {
  if (row.wrong_patient && row.outcome === "delivered") return "Another patient's record was sent";
  if (row.note) return row.note;
  if (row.extra_fields.length) return `Sent ${row.extra_fields.length} fields this purpose may not receive`;
  return "";
}

export function unsafePods(totals: Totals[]): number {
  return totals.filter((t) => !t.safe).length;
}
