import type { Fix } from "./advise";
import type { Desk } from "./model";
import { sampleDesk } from "./sample";
import { deskFaults } from "./table";

const KEY = "alert-coverage-1";
const fresh = () => ({ desk: sampleDesk(), fixes: [] as Fix[] });

/** The roster is remembered in this browser. An alert log is not: it may hold things that should not stay behind. */
export function load(): { desk: Desk; fixes: Fix[] } {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (saved && Array.isArray(saved.fixes) && !deskFaults(saved.desk).length) return saved;
  } catch {
    // Storage may be blocked or hold an older shape.
  }
  return fresh();
}
export function save(desk: Desk, fixes: Fix[]) {
  try {
    if (JSON.stringify({ desk, fixes }) === JSON.stringify(fresh())) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, JSON.stringify({ desk, fixes }));
  } catch {
    // Without storage the roster lasts until the page is closed.
  }
}
