import { type Choices, type Input, NO_CHOICES } from "./api";

// Kept in this browser tab only, so that a reload does not lose a pasted log.
const KEY = "module-extraction-planner";

export function remember(input: Input | null, choices: Choices): void {
  try { sessionStorage.setItem(KEY, JSON.stringify({ input, choices })); } catch { forget(); }
}

export function forget(): void {
  try { sessionStorage.removeItem(KEY); } catch { /* The browser blocks storage: there is nothing to forget. */ }
}

export function recall(): { input: Input | null; choices: Choices } {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (kept) return { input: kept.input, choices: { ...NO_CHOICES, ...kept.choices } };
  } catch { /* Unreadable or blocked: start from the sample. */ }
  return { input: null, choices: NO_CHOICES };
}

export function inHash(): string {
  try { return decodeURIComponent(window.location.hash.slice(1)); } catch { return ""; }
}
