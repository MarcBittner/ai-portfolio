import { parseExport, parseRevenue, parseTracker } from "./core/csv";
import type { Commitment, Review } from "./core/cycle";
import { sampleRequests, sampleSettings, sampleText } from "./core/sample";
import { plural } from "./core/text";
import type { Data, Hours, Settings, WorkItem } from "./core/types";

export interface Texts { prev: string; cur: string; tracker: string; revenue: string }
export interface State {
  texts: Texts;
  sample: boolean;
  settings: Settings;
  requests: WorkItem[];
  edits: Record<string, { wording?: string; hours?: Partial<Hours> }>;
  tried: Record<string, string>;
  commitment: Commitment | null;
  after: { cur: string; tracker: string } | null;
  last: Review | null;
}

export const fresh = (): State => ({
  texts: sampleText, sample: true, settings: sampleSettings, requests: sampleRequests, edits: {}, tried: {}, commitment: null, after: null, last: null,
});

export interface Loaded { data: Data; notes: string[] }

export function load(t: Texts): Loaded {
  const part = <T,>(name: string, f: () => T): T => {
    try {
      return f();
    } catch (e) {
      throw new Error(`${name}: ${(e as Error).message}`);
    }
  };
  const prev = part("Earlier period", () => parseExport(t.prev));
  const cur = part("Latest period", () => parseExport(t.cur));
  const tracker = part("AI answer tracker", () => parseTracker(t.tracker));
  const revenue = part("Shop revenue", () => parseRevenue(t.revenue));
  const notes = ([["Earlier period", prev], ["Latest period", cur], ["AI answer tracker", tracker], ["Shop revenue", revenue]] as const)
    .flatMap(([name, p]) => (p.skipped.length ? [`${name}: ${plural(p.skipped.length, "row")} skipped. ${p.skipped.slice(0, 2).join(" ")}`] : []));
  if (prev.days && cur.days && prev.days !== cur.days) notes.push(`The earlier period has ${prev.days} days and the latest ${cur.days}. Use the same number, or every cause is off.`);
  return { data: { prev: prev.rows, cur: cur.rows, tracker: tracker.rows, revenue: revenue.rows }, notes };
}

const KEY = "organic-search-priority-desk";

export function restore(): State {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as State | null;
    if (kept?.texts && kept.settings) {
      load(kept.texts);
      return kept;
    }
  } catch {
    sessionStorage.removeItem(KEY);
  }
  return fresh();
}

/** False when the browser refuses, for example because the export is larger than its allowance. */
export function keep(s: State): boolean {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(s));
    return true;
  } catch {
    try { sessionStorage.removeItem(KEY); } catch { /* storage is off altogether */ }
    return false;
  }
}
