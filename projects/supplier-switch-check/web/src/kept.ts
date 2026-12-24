import type { Tab } from "./App";

/** What a reload brings back: which runs this browser tab was looking at. The runs themselves stay on the server for an hour. */
export interface Kept { tab: Tab; ids: Record<Tab, string | null>; open: Record<Tab, string | null>; mine: string[] }

const KEY = "supplier-switch-check";
export function readKept(): Kept | null {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Kept | null; } catch { return null; }
}
export function keep(kept: Kept): void {
  try { sessionStorage.setItem(KEY, JSON.stringify(kept)); } catch { /* A browser that stores nothing starts from the sample again. */ }
}
