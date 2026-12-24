import { addDays, spanDays, toDay } from "./dates";
import type { ProgramId } from "./programs";
import { type Risk, type Settings, annualised, frequencyOf, requiredSize } from "./sampling";

export interface RunwayInput {
  program: ProgramId; count: number; periodStart: string; periodEnd: string; yearEnd: string; today: string; fixOn: string;
  risk: Risk; limitDays: number; lastException: string | null; settings: Settings;
}
export interface Runway {
  /** contradicted: the control failed again after the claimed fix. closed: the last possible day has already passed. */
  state: "in-time" | "too-late" | "closed" | "contradicted";
  needed: number; daysNeeded: number | null; latest: string; available: number; daysLeft: number;
}

function reviewDueDates(yearEnd: string, limitDays: number): string[] {
  const year = +yearEnd.slice(0, 4), out: string[] = [];
  for (let y = year - 2; y <= year; y++) for (const q of ["03-31", "06-30", "09-30", "12-31"]) out.push(addDays(`${y}-${q}`, limitDays));
  return out.filter((d) => d <= yearEnd).sort();
}

/** A fixed control must run often enough before year end to give a full retest sample. */
export function runway(i: RunwayInput): Runway {
  const period = spanDays(i.periodStart, i.periodEnd);
  const needed = requiredSize(frequencyOf(Math.max(1, annualised(i.count, period))), i.risk, i.settings);
  let latest: string, available: number, daysNeeded: number | null = null;
  if (i.program === "reviews") {
    const due = reviewDueDates(i.yearEnd, i.limitDays);
    latest = due[Math.max(0, due.length - needed)];
    available = due.filter((d) => d >= i.fixOn).length;
  } else {
    daysNeeded = Math.max(Math.ceil((needed * period) / i.count), i.settings.minDays);
    latest = addDays(i.yearEnd, 1 - daysNeeded);
    available = Math.max(0, Math.floor((i.count * spanDays(i.fixOn, i.yearEnd)) / period));
  }
  const state = i.lastException && i.fixOn <= i.lastException ? "contradicted"
    : i.fixOn <= latest && available >= needed ? "in-time" : latest < i.today ? "closed" : "too-late";
  return { state, needed, daysNeeded, latest, available, daysLeft: toDay(latest) - toDay(i.today) };
}
