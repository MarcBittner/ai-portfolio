import type { Approved } from "./advice";
import { readCsv, writeCsv } from "./csv";
import { callMonday, isDate } from "./dates";
import { sample } from "./sample";
import type { Portfolio } from "./types";

export interface Saved { portfolio: Portfolio; pins: Record<string, string>; approved: Approved | null; selected?: string }

const KEY = "call-sheet-1";
export const fresh = (now = new Date()): Saved => ({ portfolio: sample(callMonday(now)), pins: {}, approved: null });

const usable = (p: Portfolio) =>
  isDate(p.callDate) && !readCsv(writeCsv(p), p).errors.length && Object.values(p.rules.work).length === 3
  && Object.values(p.rules).every((r) => typeof r === "object" || Number.isFinite(r));

/** Work survives a reload in this browser only. Anything unreadable, or from another version, gives the sample. */
export function load(storage: Pick<Storage, "getItem">, now = new Date()): Saved {
  try {
    const saved = JSON.parse(storage.getItem(KEY) ?? "null") as Saved | null;
    if (!saved || !usable(saved.portfolio)) return fresh(now);
    const { portfolio, pins, approved } = saved;
    const selected = typeof saved.selected === "string" ? saved.selected : undefined;
    const untouched = !approved && !Object.keys(pins ?? {}).length && JSON.stringify(portfolio) === JSON.stringify(sample(portfolio.callDate));
    if (untouched) return { ...fresh(now), selected };
    const whole = approved && usable(approved.portfolio) && approved.portfolio.campaigns.every((c) => Array.isArray(approved.choices[c.id]?.moves));
    return { portfolio, pins: pins ?? {}, approved: whole ? approved : null, selected };
  } catch {
    return fresh(now);
  }
}

export function save(storage: Pick<Storage, "setItem">, state: Saved) {
  try {
    storage.setItem(KEY, JSON.stringify(state));
  } catch {
    // A browser that refuses storage still gets a working sheet until the tab closes.
  }
}
