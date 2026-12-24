import type { Ran, Workspace } from "./types";

const KEY = "false-pass-test-bench-1";
interface Kept { ws: Workspace; ran: Ran | null }

export function load(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return Array.isArray(k?.ws?.requirements) && Array.isArray(k.ws.tests) && typeof k.ws.build === "string" ? k : null;
  } catch {
    return null;
  }
}

export function save(k: Kept): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(k));
  } catch { /* storage can be full or switched off; the page works without it */ }
}

export function saveFile(name: string, content: Blob): void {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(content);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
