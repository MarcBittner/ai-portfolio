import { current } from "./engine";
import { faultsOf } from "./tables";
import { sample } from "./sample";
import type { Program } from "./types";

const KEY = "venue-opening-recovery-desk/1";

export interface Saved {
  program: Program;
  sought: boolean;
}

/** The saved state, or null when it is missing, damaged or from an older format. */
export function parse(text: string): Saved | null {
  try {
    const s = JSON.parse(text) as Saved;
    const p = s.program;
    const sound = p.venues.length > 0 && !faultsOf(p).length && typeof p.levers.move === "boolean" && Number.isFinite(p.today)
      && current(p).visits.every((x) => Number.isFinite(x.open) && Number.isFinite(x.loss));
    return sound ? s : null;
  } catch {
    return null;
  }
}

export function load(): Saved {
  try {
    const s = parse(localStorage.getItem(KEY) ?? "");
    if (s) return s;
  } catch {
    // Storage is switched off: start from the sample.
  }
  return { program: sample(), sought: false };
}

export function save(s: Saved): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    // The page works without storage; only a reload loses the edits.
  }
}
