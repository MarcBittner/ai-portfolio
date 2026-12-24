import type { Approved } from "./advice";
import { readCsv, writeCsv } from "./csv";
import { isDate, thisMonday } from "./dates";
import { sample } from "./sample";
import type { Portfolio } from "./types";

export interface Saved { portfolio: Portfolio; pins: Record<string, string>; approved: Approved | null }

const KEY = "call-sheet-1";
export const fresh = (now = new Date()): Saved => ({ portfolio: sample(thisMonday(now)), pins: {}, approved: null });

const usable = (p: Portfolio) =>
  isDate(p.callDate) && !readCsv(writeCsv(p), p).errors.length && Object.values(p.rules.work).length === 3
  && Object.values(p.rules).every((r) => typeof r === "object" || Number.isFinite(r));

/** Work survives a reload in this browser only. Anything unreadable, or from another version, gives the sample. */
export function load(storage: Pick<Storage, "getItem">): Saved {
  try {
    const saved = JSON.parse(storage.getItem(KEY) ?? "null") as Saved | null;
    if (!saved || !usable(saved.portfolio)) return fresh();
    const { portfolio, pins, approved } = saved;
    const whole = approved && usable(approved.portfolio) && approved.portfolio.campaigns.every((c) => Array.isArray(approved.choices[c.id]?.moves));
    return { portfolio, pins: pins ?? {}, approved: whole ? approved : null };
  } catch {
    return fresh();
  }
}

export function save(storage: Pick<Storage, "setItem">, state: Saved) {
  try {
    storage.setItem(KEY, JSON.stringify(state));
  } catch {
    // A browser that refuses storage still gets a working sheet until the tab closes.
  }
}
