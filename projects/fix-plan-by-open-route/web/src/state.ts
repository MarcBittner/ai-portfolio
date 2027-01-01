import { useEffect, useMemo, useState } from "react";
import { buildModel, type Model } from "./engine/graph";
import { FILE_NAMES, InputError, parseFiles, type FileName, type Files, type World } from "./engine/parse";
import { addDays, teamsOf, type Hours, type Pins } from "./engine/plan";
import { SAMPLE, SAMPLE_HOURS, SAMPLE_MONDAY } from "./engine/sample";

export interface Friday { files: Files; played: boolean }
export interface State { files: Files; hours: Hours; pins: Pins; monday: string; friday: Friday | null }
export const START: State = { files: SAMPLE, hours: SAMPLE_HOURS, pins: {}, monday: SAMPLE_MONDAY, friday: null };

export const TABS = { plan: "Plan of the week", routes: "Open routes", check: "Check the work", brief: "Leadership brief", files: "Files" };
export type Tab = keyof typeof TABS;
export const MAX_HOURS = 400;

const KEY = "fix-plan";
const isFiles = (f: unknown): f is Files => !!f && FILE_NAMES.every((n) => typeof (f as Files)[n] === "string");

/** What a reload brings back. Anything that no longer reads well gives way to the sample. */
export function restore(text: string | null): State {
  try {
    const s = JSON.parse(text ?? "") as State;
    if (!isFiles(s.files) || !/^\d{4}-\d{2}-\d{2}$/.test(s.monday)) return START;
    parseFiles(s.files);
    if (s.friday) { if (!isFiles(s.friday.files)) return START; parseFiles(s.friday.files); }
    const hours = Object.fromEntries(Object.entries(s.hours).filter(([, h]) => Number.isFinite(h) && h >= 0 && h <= MAX_HOURS));
    return { files: s.files, hours, pins: s.pins ?? {}, monday: s.monday, friday: s.friday ?? null };
  } catch { return START; }
}

/** A played week belongs to the plan it was played from, so a new plan clears it. Files the reader brought stay. */
export function replan(s: State, part: Partial<Pick<State, "hours" | "pins" | "monday">>): State {
  const next = { ...s, ...part };
  const same = (["hours", "pins", "monday"] as const).every((k) => JSON.stringify(next[k]) === JSON.stringify(s[k]));
  return same ? s : { ...next, friday: s.friday?.played ? null : s.friday };
}

export const mondayOf = (day: string) => addDays(day, -((new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7));
export const hoursFor = (w: World, old: Hours): Hours => Object.fromEntries(teamsOf(w).map((t) => [t, old[t] ?? 8]));

export function read(files: Files): { world: World } | { file: FileName; message: string } {
  try { const world = parseFiles(files); buildModel(world); return { world }; } catch (e) {
    if (e instanceof InputError) return { file: e.file, message: e.message };
    return { file: "instances.json", message: "These files do not have the expected shape. Paste the whole output of each command." };
  }
}

export function useStored(): [State, (change: (s: State) => State) => void] {
  const [state, set] = useState(() => { try { return restore(sessionStorage.getItem(KEY)); } catch { return START; } });
  useEffect(() => {
    // Storage can be full or forbidden; the page then works without a memory.
    try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* see above */ }
  }, [state]);
  return [state, set];
}

export const tabOf = (hash: string): Tab => (Object.keys(TABS) as Tab[]).find((t) => `#${t}` === hash) ?? "plan";

export function useTab(): [Tab, (t: Tab) => void] {
  const now = () => tabOf(location.hash);
  const [tab, set] = useState(now);
  useEffect(() => { const f = () => { set(now()); scrollTo(0, 0); }; addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  return [tab, (t) => { location.hash = t; }];
}

export function useModel(files: Files): { world: World; model: Model } {
  return useMemo(() => { const world = parseFiles(files); return { world, model: buildModel(world) }; }, [files]);
}
