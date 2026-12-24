import type { Action, Comparison, Home, Hop, Option, Settings, Status } from "./types";

export const STATUS: Record<Status, string> = {
  for_sale: "For sale", pending: "Pending", sold: "Sold", off_market: "Off market",
};
export const statusWord = (s: Status | null) => (s ? STATUS[s] : "Not in the log");
export const money = (n: number | null) => (n === null ? "No price in the log" : `$${Math.round(n).toLocaleString("en-US")}`);
const count = (one: string) => (n: number) => `${n} ${n === 1 ? one : `${one}s`}`;
export const homes = count("home"), days = count("day"), lines = count("line");

export function span(seconds: number): string {
  if (seconds < 120) return `${Math.round(seconds)} s`;
  const minutes = Math.floor(seconds / 60);
  return minutes < 120 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export type HopState = "right" | "broke" | "copied" | "unknown";

/** The step that broke, and the steps after it that only passed the wrong answer on. */
export function hopStates(home: Home): Record<Hop, HopState> {
  const wrong = (id: string) => home.surfaces.find((s) => s.id === id)?.state === "wrong";
  const broke = (hop: Hop) => home.faults.some((f) => f.hop === hop);
  const state = (hop: Hop, id?: string): HopState => (broke(hop) ? "broke" : id && wrong(id) ? "copied" : "right");
  if (home.verdict === "conflict") return { feed: "broke", store: "unknown", index: "unknown", page: "unknown" };
  return { feed: state("feed"), store: state("store", "dashboard"), index: state("index", "search"), page: state("page", "page") };
}

/** Other wrong homes with exactly the same causes. */
export function sameCause(all: Home[], home: Home): Home[] {
  const key = (h: Home) => h.faults.map((f) => `${f.hop}.${f.cause}`).join();
  return all.filter((h) => h.verdict === "wrong" && key(h) === key(home));
}

export function findOption(c: Comparison, changes: string[]): Option {
  const key = [...changes].sort().join();
  return c.options.find((o) => o.changes.join() === key) ?? c.options[0];
}

export const names = (c: Comparison, changes: string[]) =>
  changes.map((k) => c.changes[k].name).join(" + ") || "Change nothing";

export const DEFAULT_SETTINGS: Settings = {
  read_limit: 8, sweep_min: 5, days: { version_check: 2, retry: 1, fill_check: 2, short_ttl: 0.5, sweep: 4 },
};

export type Tab = "homes" | "change" | "log";
export const tabOf = (hash: string): Tab | null =>
  (["homes", "change", "log"] as const).find((t) => `#${t}` === hash) ?? null;
export interface Saved { log: string | null; actions: Action[]; target: number; selected: string | null; tab: Tab; settings: Settings }
export const FRESH: Saved = { log: null, actions: [], target: 300, selected: null, tab: "homes", settings: DEFAULT_SETTINGS };

/** What this browser tab stored, or a fresh start when it is missing or damaged. */
export function restore(text: string | null): Saved {
  try {
    const s = JSON.parse(text ?? "null");
    if (s && Array.isArray(s.actions) && typeof s.target === "number" && ["homes", "change", "log"].includes(s.tab)
      && (s.log === null || typeof s.log === "string") && typeof s.settings?.days?.sweep === "number") return s;
  } catch { /* damaged: start fresh */ }
  return FRESH;
}
