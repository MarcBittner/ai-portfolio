import { RULES, START } from "./defaults";
import type { Settings } from "./engine";
import { SAMPLE } from "./sample";
import { readAll, type Texts } from "./tables";
import type { Dates } from "./words";

export type Tab = "promises" | "books" | "ways" | "plan" | "note" | "data";
export const TABS: Record<Tab, string> = { promises: "Promises", books: "Two books", ways: "Ways out", plan: "Quarter plan", note: "Decision note", data: "Your data" };
export interface Signed { at: string; text: string; dates: Dates }
export interface State {
  texts: Texts; own: boolean; set: Settings; sorted: boolean; replayed: boolean; option: string | null; signed: Signed | null;
  change: { cause: string; dates: Dates; option: string } | null;
}

const KEY = "platform-run-change-planner-1";
export const fresh = (): State => ({ texts: SAMPLE, own: false, set: { ...START, rules: { ...RULES } }, sorted: false, replayed: false, option: null, signed: null, change: null });

const number = (n: unknown): n is number => typeof n === "number" && Number.isFinite(n) && n >= 0;
function sound(s: State): boolean {
  const t = s.set;
  return (t.cover === "avg" || number(t.cover)) && [t.warranty, t.cap, t.rate, t.runBudget, t.changeBudget].every(number) &&
    Array.isArray(t.freeze) && t.freeze.every(number) && Object.values(t.choice).every((c) => c === "keep" || c === "stop") &&
    Object.values(t.rules).every((r) => ["run", "change", "warranty"].includes(r)) && readAll(s.texts).data !== null &&
    (s.signed === null || (typeof s.signed.text === "string" && typeof s.signed.at === "string" && typeof s.signed.dates === "object"));
}

/** What this browser kept, or the sample when there is nothing or it cannot be read. */
export function load(store: Pick<Storage, "getItem"> | undefined): State {
  try {
    const kept = JSON.parse(store?.getItem(KEY) ?? "null") as Partial<State> | null;
    if (!kept) return fresh();
    const s = { ...fresh(), ...kept, change: null } as State;
    if (!s.own) s.texts = SAMPLE;
    return sound(s) ? s : fresh();
  } catch {
    return fresh();
  }
}

export function save(store: Pick<Storage, "setItem"> | undefined, s: State): boolean {
  try {
    store?.setItem(KEY, JSON.stringify({ ...s, texts: s.own ? s.texts : null, change: null }));
    return !!store;
  } catch {
    return false;
  }
}
