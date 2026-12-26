import { readTables, writeTables, type Tables } from "./csv";
import { SAMPLE, SETTINGS } from "./sample";
import type { Data, Locks, Settings } from "./types";

export interface State { data: Data; locks: Locks }
const KEY = "fund-hold-stop-desk";

export const LIMITS: Record<Exclude<keyof Settings, "horizon">, [number, number]> = {
  weeksPerEngineer: [1, 13], weekCost: [0, 50000], stopCost: [0, 1000000], estimatePct: [0, 100], logWeeks: [1, 104], contract: [0, 1e8],
};

export function sampleState(): State {
  const r = readTables(SAMPLE, SETTINGS);
  if (!r.ok) throw new Error(r.errors[0].text);
  return { data: r.data, locks: {} };
}

export const save = (s: State): string => JSON.stringify({ tables: writeTables(s.data), settings: s.data.settings, locks: s.locks });

/** Kept work goes through the same checks as a pasted table. Anything that fails them is dropped. */
export function load(text: string | null): State | null {
  try {
    const raw = JSON.parse(text ?? "") as { tables: Tables; settings: Settings; locks: Locks };
    const s = raw.settings;
    const settings = { ...SETTINGS, horizon: s.horizon === 8 ? 8 : 4 } as Settings;
    for (const [k, [min, max]] of Object.entries(LIMITS) as [keyof typeof LIMITS, [number, number]][]) {
      if (typeof s[k] === "number" && s[k] >= min && s[k] <= max) settings[k] = s[k];
    }
    const r = readTables(raw.tables, settings);
    return r.ok ? { data: r.data, locks: keepLocks(r.data, raw.locks) } : null;
  } catch {
    return null;
  }
}

export const keepLocks = (d: Data, locks: Locks): Locks =>
  Object.fromEntries(Object.entries(locks ?? {}).filter(([n, l]) => d.work.some((w) => w.name === n) && (l === "promise" || l === "out")));

// A browser can refuse storage altogether; the desk then works without a memory.
export const remember = (s: State) => { try { localStorage.setItem(KEY, save(s)); } catch { /* no storage */ } };
export const recall = (): State | null => { try { return load(localStorage.getItem(KEY)); } catch { return null; } };
export const forget = () => { try { localStorage.removeItem(KEY); } catch { /* no storage */ } };
