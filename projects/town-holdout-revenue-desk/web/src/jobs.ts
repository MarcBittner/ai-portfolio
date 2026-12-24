import type { Job } from "./types";

export const JOBS: Record<Job, { name: string; short: string }> = {
  date: { name: "Fill the room on a date", short: "one-date" },
  steady: { name: "Get steady calls all year", short: "steady-calls" },
  news: { name: "Tell the town something changed", short: "news" },
};
export const JOB_KEYS = Object.keys(JOBS) as Job[];

/** Wording that points to one job with little doubt. Everything else waits for a closer read. */
const CLEAR: Record<Job, RegExp> = {
  date: /\b(tickets?|concert|fundraiser|open mic|sign-?ups? for (our|the)|on (saturday|sunday|friday)|night on|festival|recital)\b/i,
  steady: /\b(steady (calls|work|jobs|bookings)|all year|every (week|month)|year[- ]round|regular (calls|customers|bookings))\b/i,
  news: /\b(we (have |just )?moved|new (owner|owners|location|address|hours|menu)|just opened|grand opening|now open|reopen(ed|ing)?)\b/i,
};

export function readClear(answer: string): Job | null {
  const hits = JOB_KEYS.filter((j) => CLEAR[j].test(answer));
  return hits.length === 1 ? hits[0] : null;
}
