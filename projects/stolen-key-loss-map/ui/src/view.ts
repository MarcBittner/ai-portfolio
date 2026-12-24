import type { Decision, Loss, Outcome, Report, Told } from "./types";

export const full = (l: Loss | null | undefined): string => (l == null ? "?" : l === "no limit" ? l : l.toLocaleString("en-US"));

/** Short enough for a matrix cell: 1.49M, 30k, no limit. */
export function short(l: Loss): string {
  if (l === "no limit") return l;
  if (l >= 1_000_000) return `${trim(l / 1_000_000)}M`;
  if (l >= 1_000) return `${trim(l / 1_000)}k`;
  return String(l);
}
const trim = (n: number) => (n >= 100 ? n.toFixed(0) : n.toFixed(2).replace(/\.?0+$/, ""));

/** Depth of the tint, 0 to 4. The number is always written too. */
export function depth(l: Loss): number {
  if (l === "no limit") return 4;
  return l === 0 ? 0 : l < 100_000 ? 1 : l < 1_000_000 ? 2 : l < 5_000_000 ? 3 : 4;
}

export function outcomeOf(report: Report, stolen: string[]): Outcome | undefined {
  if (stolen.length === 1) return report.rows.find((r) => r.id === stolen[0]);
  return report.pairs.find((p) => stolen.includes(p.a) && stolen.includes(p.b));
}

export const clock = (minute: number) => `${Math.floor(minute / 60)}:${String(minute % 60).padStart(2, "0")}`;

export function verdictText(d: Decision): string {
  if (d.verdict === "blocked") return "Blocked";
  return d.verdict === "person" ? "Needs a person" : "Passes";
}

export const answerTo = (told: Told[], n: number | null) => (n == null ? undefined : told.find((t) => t.n === n));

/** The two numbers come from different places: one from the search, one from the ledger's accounts. */
export function comparison(computed: Loss, measured: Loss | null, finished: boolean): { text: string; state: "wait" | "equal" | "differ" } {
  if (!finished || measured == null) return { text: "The thief is still at work.", state: "wait" };
  return computed === measured ? { text: "Equal", state: "equal" } : { text: "Different: the model is wrong here", state: "differ" };
}

export const bytes = (text: string) => new TextEncoder().encode(text).length;
export const LIMIT = 100 * 1024;
