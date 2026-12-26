import type { Ask, Detail, Verdict } from "./types";

export const FRESH: Ask = {
  system: "loans", table: "", kind: "line", fix: { detail: "1", per_day: 1000, keys: 1, days: 1, careful: false },
  bar: { theft: 95, leak: 60 }, customers: [12, 40, 85, 160, 420],
};
export const DETAILS: [Detail, string][] = [["full", "Full score, 0.7314…"], ["2", "Score with 2 decimals, 0.73"], ["1", "Score with 1 decimal, 0.7"], ["label", "Only yes or no"]];
export const STAMP: Record<Verdict, string> = { open: "Stays open", closed: "Can be closed", unclear: "Not settled" };

export const percent = (v: number | null) => (v === null ? "nothing" : `${(100 * v).toFixed(1).replace(".0", "")}%`);
export const count = (n: number) => n.toLocaleString("en-US");

/** "12, 40; 85" to numbers, or null when a part is no whole number of calls. */
export function customers(text: string): number[] | null {
  const parts = text.split(/[\s,;]+/).filter(Boolean);
  const n = parts.map(Number);
  return n.length > 0 && n.length <= 50 && n.every((x) => Number.isInteger(x) && x >= 1 && x <= 1_000_000) ? n : null;
}

export function whole(text: string, most: number): number | null {
  const n = Number(text);
  return text.trim() !== "" && Number.isInteger(n) && n >= 1 && n <= most ? n : null;
}

/** What the reader should notice first, in one sentence. */
export function headline(theft: Verdict, leak: Verdict): string {
  const open = [theft, leak].filter((v) => v === "open").length;
  if (open === 2) return "Do not close either finding";
  if (open === 1) return "One finding stays open";
  if (theft === "closed" && leak === "closed") return "Both findings can be closed";
  return "No finding is proven open, but not all can be closed";
}
