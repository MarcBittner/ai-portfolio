import { useEffect, useState } from "react";
import { readBook } from "./parse.ts";
import type { Texts } from "./parse.ts";
import { SAMPLE, SAMPLE_WEEK } from "./sample.ts";
import { addDays } from "./time.ts";
import { DEFAULTS, NO_CHANGE } from "./types.ts";
import type { Book, Plan, Settings } from "./types.ts";

export interface Desk {
  texts: Texts;
  own: boolean;
  monday: string;
  settings: Settings;
  plan: Plan;
}

export const SAMPLE_DESK: Desk = { texts: SAMPLE, own: false, monday: SAMPLE_WEEK, settings: DEFAULTS, plan: NO_CHANGE };
export const WEEKS_AHEAD = 20;
const KEY = "managed-soc-monday-plan";

export const weeksFor = (book: Book) => Array.from({ length: WEEKS_AHEAD + 1 }, (_, i) => addDays(book.logWeek, 7 * (i + 1)));

/** Drops the parts of a plan that no longer fit the data, such as a shift that was removed. */
export function fitPlan(plan: Plan, book: Book): Plan {
  const shift = (i: number | undefined | null) => typeof i === "number" && !!book.shifts[i]?.heads;
  return {
    move: shift(plan.move?.shift) ? plan.move : null,
    group: plan.group && book.alerts.some((a) => a.client === plan.group!.client && a.rule === plan.group!.rule) ? plan.group : null,
    night: plan.night,
    hire: shift(plan.hire) ? plan.hire : null,
    hold: plan.hold.filter((name) => book.clients.some((c) => c.planned && c.name === name)),
  };
}

/** The desk of this browser tab, if one was kept and still reads without a fault. */
function kept(): Desk {
  try {
    const d = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Desk | null;
    const { book } = d ? readBook(d.texts) : { book: null };
    if (!d || !book) return SAMPLE_DESK;
    const settings = { ...DEFAULTS };
    for (const k of Object.keys(DEFAULTS) as (keyof Settings)[]) if (Number.isFinite(d.settings[k])) settings[k] = d.settings[k];
    return { ...d, settings, plan: fitPlan(d.plan, book), monday: weeksFor(book).includes(d.monday) ? d.monday : weeksFor(book)[1] };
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

export function useRoute(): string {
  const read = () => (location.hash === "#data" ? "data" : "plan");
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const change = () => {
      setRoute(read());
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  return route;
}

/** Lets the page draw between two pieces of long work. */
export const breathe = () => new Promise<void>((done) => setTimeout(done, 0));
