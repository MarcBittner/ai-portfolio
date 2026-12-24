import { SAMPLE, peakWeek } from "./engine/sample";
import { LABOR_FIELDS, MONEY_FIELDS, STANDARDS } from "./engine/standards";
import { MAX_STORES, readRoster, readStores, rosterCsv, storesCsv } from "./engine/csv";
import type { Ask, StorePlan } from "./engine/plan";
import type { Shift, Standards, Store } from "./engine/types";

export type WeekKind = "normal" | "peak";
export interface Release { print: string; brief: string; shifts: Shift[] }

export interface AppState {
  week: WeekKind;
  ask: Ask;
  std: Standards;
  stores: Record<WeekKind, Store[]>;
  /** Fixes applied by the reader, by week and store name. */
  log: Record<WeekKind, Record<string, string[]>>;
  released: Record<WeekKind, Record<string, Release>>;
}

export const ASK_LIMITS = { hours: [0, 5000], daysAhead: [0, 90], acceptPerHour: [0, 1000], maxSharePct: [0, 50] } as const;

export const sampleState = (): AppState => ({
  week: "normal",
  ask: { hours: 120, acceptPerHour: 0, maxSharePct: 6, daysAhead: 10, flatFrom: "opening" },
  std: { ...STANDARDS },
  stores: { normal: SAMPLE, peak: peakWeek(SAMPLE) },
  log: { normal: {}, peak: {} },
  released: { normal: {}, peak: {} },
});

/** Changes when anything a store was told no longer matches the plan. */
export function fingerprint(row: StorePlan, std: Standards): string {
  const text = JSON.stringify([row.store, row.plan.shifts, std]);
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = (Math.imul(h, 33) ^ text.charCodeAt(i)) >>> 0;
  return h.toString(36) + text.length.toString(36);
}

const KEY = "store-hours-giveback/1";

interface Saved { week: WeekKind; ask: Ask; std: Standards; csv: Record<WeekKind, [stores: string, roster: string]>; log: AppState["log"]; released: AppState["released"] }

export function pack(s: AppState): string {
  const csv = { normal: [storesCsv(s.stores.normal), rosterCsv(s.stores.normal)], peak: [storesCsv(s.stores.peak), rosterCsv(s.stores.peak)] };
  return JSON.stringify({ week: s.week, ask: s.ask, std: s.std, csv, log: s.log, released: s.released } as Saved);
}

/** A saved session goes through the same checks as an uploaded file. Anything odd and the sample is used. */
export function unpack(text: string | null): AppState | null {
  if (!text) return null;
  try {
    const raw = JSON.parse(text) as Saved;
    const load = (k: WeekKind) => {
      const stores = readStores(raw.csv[k][0], []).value;
      if (!stores || stores.length > MAX_STORES) throw new Error("stores");
      if (raw.csv[k][1].trim().split("\n").length < 2) return stores;
      const full = readRoster(raw.csv[k][1], stores).value;
      if (!full) throw new Error("roster");
      return full;
    };
    const std = { ...STANDARDS };
    for (const f of [...LABOR_FIELDS, ...MONEY_FIELDS]) {
      const n = raw.std[f.key];
      if (!(typeof n === "number" && n >= f.min && n <= f.max)) throw new Error(f.key);
      std[f.key] = n;
    }
    for (const [k, [min, max]] of Object.entries(ASK_LIMITS)) {
      const n = raw.ask[k as keyof typeof ASK_LIMITS];
      if (!(typeof n === "number" && n >= min && n <= max)) throw new Error(k);
    }
    return {
      week: raw.week === "peak" ? "peak" : "normal",
      ask: { ...raw.ask, flatFrom: raw.ask.flatFrom === "closing" ? "closing" : "opening" },
      std,
      stores: { normal: load("normal"), peak: load("peak") },
      log: { normal: { ...raw.log.normal }, peak: { ...raw.log.peak } },
      released: { normal: { ...raw.released.normal }, peak: { ...raw.released.peak } },
    };
  } catch {
    return null;
  }
}

export function load(): AppState {
  try { return unpack(localStorage.getItem(KEY)) ?? sampleState(); } catch { return sampleState(); }
}

export function save(s: AppState) {
  try { localStorage.setItem(KEY, pack(s)); } catch { /* private windows may refuse storage; the page still works */ }
}
