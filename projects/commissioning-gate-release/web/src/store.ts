import { sample } from "./sample";
import { check } from "./tables";
import type { Data } from "./types";

const KEY = "commissioning-gate-release:1";

export function load(): Data {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "null") as Data | null;
    if (kept && check(kept).length === 0) return kept;
  } catch { /* A broken or blocked store gives the sample. */ }
  return sample();
}
/** False when the browser refuses to keep it. */
export function save(d: Data): boolean {
  try { localStorage.setItem(KEY, JSON.stringify(d)); return true; } catch { return false; }
}
