import { useEffect, useState } from "react";
import { isMonday } from "./dates.ts";
import { read } from "./parse.ts";
import type { Texts } from "./parse.ts";
import { SAMPLE, SAMPLE_MONDAY } from "./sample.ts";
import { CRAFTS } from "./types.ts";
import type { Expected, Plan, Studio } from "./types.ts";

export interface Desk {
  texts: Texts;
  own: boolean;
  monday: string;
  /** Null: the week as it stands. */
  plan: Plan | null;
  found: boolean;
  /** False when the search behind the plan could not try everything. */
  complete: boolean;
  refused: string[];
  expected: Expected;
}

export const SAMPLE_DESK: Desk = { texts: SAMPLE, own: false, monday: SAMPLE_MONDAY, plan: null, found: false, complete: true, refused: [], expected: {} };
const KEY = "studio-monday-launch-call-1";

/** True when a kept plan still speaks about this studio and nothing else. */
export function fits(plan: Plan, s: Studio): boolean {
  const names = s.jobs.filter((j) => j.signed).map((j) => j.name).sort();
  const parts = new Map(s.jobs.flatMap((j) => j.parts.map((p) => [p.key, p.ways] as const)));
  return [...plan.order].sort().join("\n") === names.join("\n") && plan.freelance.length === CRAFTS.length &&
    plan.freelance.every((n) => Number.isInteger(n) && n >= 0) &&
    Object.entries(plan.ways).every(([k, w]) => !!parts.get(k)?.includes(w));
}

/** The desk of this browser tab, if one was kept and still reads without a fault. */
function kept(): Desk {
  try {
    const d = { ...SAMPLE_DESK, ...(JSON.parse(sessionStorage.getItem(KEY) ?? "{}") as Partial<Desk>) };
    if (!isMonday(d.monday)) return SAMPLE_DESK;
    const { studio } = read(d.texts, d.monday);
    if (!studio) return SAMPLE_DESK;
    return d.plan && !fits(d.plan, studio) ? { ...d, plan: null, found: false, refused: [], expected: {} } : d;
  } catch {
    return SAMPLE_DESK;
  }
}

export function useDesk() {
  const [desk, setDesk] = useState(kept);
  useEffect(() => {
    try {
      if (desk === SAMPLE_DESK) sessionStorage.removeItem(KEY);
      else sessionStorage.setItem(KEY, JSON.stringify(desk));
    } catch {
      // A full or blocked store only means that a reload starts from the sample.
    }
  }, [desk]);
  return [desk, setDesk] as const;
}

export function useRoute(): "data" | "week" {
  const now = () => (location.hash === "#data" ? "data" : "week");
  const [route, setRoute] = useState<"data" | "week">(now);
  useEffect(() => {
    const change = () => {
      setRoute(now());
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  return route;
}
