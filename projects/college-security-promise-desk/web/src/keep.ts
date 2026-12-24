import { type Choices, NO_CHOICES, type Tables } from "./api";

// Kept in this browser tab only, so that a reload does not lose pasted tables or answers.
const KEY = "college-security-promise-desk";

export function remember(tables: Tables | null, choices: Choices): void {
  try { sessionStorage.setItem(KEY, JSON.stringify({ tables, choices })); } catch { /* Storage is blocked or full. */ }
}

export function forget(): void {
  try { sessionStorage.removeItem(KEY); } catch { /* Nothing was kept. */ }
}

export function recall(): { tables: Tables | null; choices: Choices } {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (kept) return { tables: kept.tables, choices: { ...NO_CHOICES, ...kept.choices } };
  } catch { /* Unreadable or blocked: start from the sample. */ }
  return { tables: null, choices: NO_CHOICES };
}
