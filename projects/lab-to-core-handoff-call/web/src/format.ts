import type { Call, CellState } from "./types";

const at = (d: string) => new Date(d + "T00:00:00Z");
export const day = (d: string) => at(d).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" }).replace(",", "");
export const shortDay = (d: string) => at(d).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
export const money = (n: number) => "$" + Math.round(n).toLocaleString("en-US");
export const count = (n: number, one: string) => `${Math.round(n * 10) / 10} ${one}${n === 1 ? "" : "s"}`;

export const STATE: Record<CellState, [string, string]> = {
  holds: ["Still proved", "good"], ownWork: ["Agent tested its own code", "warn"], smallScale: ["Shown at a smaller load", "warn"],
  stale: ["Code changed since", "warn"], neverShown: ["Never shown", "none"], retest: ["Fixed, not run again", "warn"],
  unstable: ["Fails and passes on the same code", "bad"], failed: ["Fails", "bad"],
};

export const CALL: Record<Call, [string, string]> = {
  take: ["Hand over", "good"], next: ["Next opening", "warn"], later: ["Later", "warn"], late: ["Not ready", "warn"], fix: ["Blocked", "bad"], stop: ["Stop", "bad"],
};
