import type { Bet, BetResult, Decision, Review } from "./types";

export const DECISION: Record<Decision, string> = {
  transfer: "Transfer to product", scale: "Scale", wait: "Passed, waits", continue: "Continue", pause: "Pause", stop: "Stop",
};
export const GROUPS: { title: string; kinds: Decision[] }[] = [
  { title: "Goes this quarter", kinds: ["transfer", "scale"] },
  { title: "Passed, but no people for it yet", kinds: ["wait"] },
  { title: "Gets more time", kinds: ["continue", "pause"] },
  { title: "Stops", kinds: ["stop"] },
];
export const SKILLS = { agent: "Agent engineers", integration: "Integration engineers", validation: "Validation specialists", platform: "Platform engineers" } as const;
export const HUBS = { east: "East", west: "West" } as const;

export const asks = (b: Bet, review: Review) =>
  b.asks === "continue" ? `${review.rules.extension_weeks} more weeks` : b.asks === "transfer" ? "Move to product" : "Scale";

export function money(v: number): string {
  const a = Math.abs(v);
  const text = a >= 999_500 ? `$${(a / 1e6).toFixed(1)}M` : a >= 1000 ? `$${Math.round(a / 1e3)}K` : `$${Math.round(a)}`;
  return v < 0 && text !== "$0" ? `-${text}` : text;
}

/** Left end of the shared scale: a round ten below everything drawn on it. */
export function axisStart(bets: Bet[], results: BetResult[]): number {
  const low = Math.min(60, ...bets.flatMap((b) => [b.bar, b.claimed]), ...results.filter((r) => r.cases > 0).map((r) => 100 * r.low));
  return Math.max(0, Math.min(90, Math.floor((low - 1) / 10) * 10));
}

export const place = (value: number, start: number) => Math.max(0, Math.min(100, ((value - start) / (100 - start)) * 100));

/** The bet to open first: one that would stop although its squad asks for something, the smallest log first. */
export function firstToOpen(results: BetResult[]): string | null {
  const stops = results.filter((r) => r.advice === "stop").sort((a, b) => a.cases - b.cases);
  return (stops[0] ?? results[0])?.id ?? null;
}

/** Reads a number field; empty or broken text gives null, so the last good value stays. */
export function readNumber(text: string, min: number, max: number, whole = false): number | null {
  const v = Number(text.replace(/,/g, "").trim());
  if (!text.trim() || !Number.isFinite(v) || v < min || v > max || (whole && !Number.isInteger(v))) return null;
  return v;
}

export function setCall(review: Review, id: string, call: "stop" | "continue" | "go" | null): Review {
  const calls = { ...review.calls };
  if (call) calls[id] = call;
  else delete calls[id];
  return { ...review, calls };
}
