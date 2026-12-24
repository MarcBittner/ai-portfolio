import { parseFeatures, parseRequests, parseResults, parseRows } from "./engine/csv";
import { buildPlan } from "./engine/plan";
import type { Shipped } from "./engine/results";
import { LOUD_REQUEST, SAMPLE_FEATURES, SAMPLE_REQUESTS, SAMPLE_RESULTS, SAMPLE_ROWS, SAMPLE_SETTINGS } from "./engine/sample";
import type { Desk, WorkRequest } from "./engine/types";

export interface Raw { rows: string; features: string; requests: string; results: string }
export interface State { desk: Desk; shipped: Shipped[]; loud: WorkRequest | null; raw: Raw }

const KEY = "search-request-ranking-desk.1";

export function sample(): State {
  const raw = { rows: SAMPLE_ROWS, features: SAMPLE_FEATURES, requests: SAMPLE_REQUESTS, results: SAMPLE_RESULTS };
  return {
    raw, shipped: parseResults(raw.results), loud: { ...parseRequests(LOUD_REQUEST)[0], id: "loud" },
    desk: { rows: parseRows(raw.rows), features: parseFeatures(raw.features), requests: parseRequests(raw.requests), settings: structuredClone(SAMPLE_SETTINGS), learned: [] },
  };
}

export function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as State | null;
    if (s) { buildPlan(s.desk); parseResults(s.raw.results); return s; }
  } catch { /* a damaged or old save is replaced by the sample */ }
  return sample();
}

/** False when the browser refuses to keep it, so the page can say so. */
export function save(s: State): boolean {
  try { localStorage.setItem(KEY, JSON.stringify(s)); return true; } catch { return false; }
}
