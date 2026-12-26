import { faultsOf } from "./tables";
import { sample } from "./sample";
import type { Program } from "./types";

const KEY = "venue-opening-recovery-desk/1";

export interface Saved {
  program: Program;
  sought: boolean;
}

export function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "") as Saved;
    if (s.program.venues.length && !faultsOf(s.program).length) return s;
  } catch {
    // Nothing saved, storage switched off, or an older format: start from the sample.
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
