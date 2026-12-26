import { faults, type Inputs } from "./model";
import { sample } from "./sample";

const KEY = "sign-before-readout-1";

/** The reader's plan stays in this browser. The untouched sample is rebuilt so that its dates stay ahead of today. */
export function load(monday: string): Inputs {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null") as Inputs | null;
    if (saved && !faults(saved, monday).length && typeof saved.forced === "object" && saved.forced) return saved;
  } catch {
    // Storage may be blocked or hold an older shape.
  }
  return sample(monday);
}

export function save(x: Inputs, monday: string) {
  try {
    if (JSON.stringify(x) === JSON.stringify(sample(monday))) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, JSON.stringify(x));
  } catch {
    // Without storage the plan lasts until the page is closed.
  }
}
