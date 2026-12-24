import type { Case, Label } from "./types";

const KEY = "threat-answer-label-gate-1";
export interface Kept { labels: Label[]; own: Case | null; sources: string | null }

export function load(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return k && Array.isArray(k.labels) && k.labels.every((l: Label) => l && typeof l.question === "string" && l.scores) ? k : null;
  } catch {
    return null;
  }
}

export function save(k: Kept): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(k));
  } catch { /* storage can be full or switched off; the page works without it */ }
}

export function forget(): void {
  try {
    localStorage.removeItem(KEY);
  } catch { /* nothing was kept */ }
}

export function saveFile(name: string, text: string): void {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "application/x-ndjson" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
