import type { Answer, Event, Job, Place, State, Week } from "./types";

export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const FRESH: State = { week: null, tables: null, events: [{ type: "away", person: "Priya", until: "Wed" }], steps: [], reserve: 20, notice: 2 };
export const KIND = { directive: "Directive", audit: "Assessors", own: "Own date", none: "No date" };

/** The blocks of the week in time order: each working day, and each window after its day. */
export function blocks(week: Week): string[] {
  return DAYS.flatMap((d) => [...(d === "Sat" ? [] : [d]), ...(week.windows.some((w) => w.day === d) ? [`${d} window`] : [])]);
}

export function late(job: Job, place?: Place): boolean {
  return job.due !== "later" && (!place || DAYS.indexOf(place.block.slice(0, 3)) > DAYS.indexOf(job.due));
}

export function saysEvent(e: Event): string {
  if (e.type === "away") return `${e.person} is out until ${e.until}`;
  if (e.type === "failed") return `${e.job} failed on Monday, repair takes ${e.hours} h`;
  return `${e.job} is now due ${e.due}, set by a directive`;
}

export const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** A second event about the same person or job replaces the first. */
export function withEvent(events: Event[], e: Event): Event[] {
  const key = (x: Event) => `${x.type}:${x.type === "away" ? x.person : x.job}`;
  return [...events.filter((x) => key(x) !== key(e)), e];
}

export function headline(a: Answer): string {
  const n = a.dated - a.kept;
  if (a.dated === 0) return "No job has a date this week";
  if (a.dated === 1) return n ? "The one date breaks this week" : "The one date holds this week";
  if (n === 0) return `All ${a.dated} dates hold this week`;
  return `${n} of ${a.dated} dates ${n === 1 ? "breaks" : "break"} this week`;
}

export function load(a: Answer, person: string): { used: number; room: number } {
  const used = a.week.jobs.filter((j) => a.places[j.id]?.person === person && j.where === "desk").reduce((s, j) => s + j.hours, 0);
  return { used, room: Object.values(a.room[person] ?? {}).reduce((s, h) => s + h, 0) };
}
