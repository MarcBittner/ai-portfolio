import { JOB_KEYS } from "./jobs";
import { HOUSE } from "./sample";
import type { Job, Rules } from "./types";
import type { Approval } from "./words";

export interface Reading { job: Job; by: "model" | "rules" | "you"; words: string }
export interface Saved {
  rules: Rules;
  runCost: Record<string, number>;
  /** Change id, then the answer as written. */
  read: Record<string, Record<string, Reading>>;
  approved: Record<string, Approval>;
  lateLoaded: string[];
}

const KEY = "town-holdout-1";
export const fresh = (): Saved => ({ rules: HOUSE, runCost: {}, read: {}, approved: {}, lateLoaded: [] });
const isObject = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);

/** Work survives a reload in this browser only. Anything this version cannot read gives the sample. */
export function load(storage: Pick<Storage, "getItem">): Saved {
  try {
    const s = JSON.parse(storage.getItem(KEY) ?? "null") as Saved | null;
    const ok = isObject(s) && isObject(s.rules) && Object.keys(HOUSE).every((k) => Number.isFinite(s.rules[k as keyof Rules]))
      && isObject(s.runCost) && Object.values(s.runCost).every(Number.isFinite)
      && isObject(s.read) && Object.values(s.read).every((m) => isObject(m) && Object.values(m).every((r) => isObject(r) && JOB_KEYS.includes(r.job as Job)))
      && isObject(s.approved) && Object.values(s.approved).every((a) => isObject(a) && isObject(a.scope) && Number.isFinite(a.value))
      && Array.isArray(s.lateLoaded);
    return ok ? s : fresh();
  } catch {
    return fresh();
  }
}

export function save(storage: Pick<Storage, "setItem">, s: Saved, own = "yours") {
  const drop = <T,>(r: Record<string, T>) => Object.fromEntries(Object.entries(r).filter(([id]) => id !== own));
  try {
    storage.setItem(KEY, JSON.stringify({ ...s, runCost: drop(s.runCost), read: drop(s.read), approved: drop(s.approved) }));
  } catch {
    // A browser that refuses storage still gets a working desk until the tab closes.
  }
}
