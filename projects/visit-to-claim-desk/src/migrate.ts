import { minutes, unitsFor } from "./evv.js";

export const AGENCIES = [
  { id: "northfield", name: "Northfield Supports" },
  { id: "bluegate", name: "Bluegate Services" },
  { id: "fernway", name: "Fernway Community Care" },
] as const;
export type AgencyId = (typeof AGENCIES)[number]["id"];

export interface Past { id: string; start: string; end: string; location: boolean; rateCents: number }

const hhmm = (m: number) => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

/** A fixed month of past visits per agency, generated from a seed so every run compares the same rows. */
export function history(agency: AgencyId, n = 240): Past[] {
  let s = AGENCIES.findIndex((a) => a.id === agency) * 7919 + 17;
  const rnd = (k: number) => (s = (s * 48271) % 2147483647) % k;
  const odd = { northfield: 4, bluegate: 7, fernway: 3 }[agency];
  return Array.from({ length: n }, (_, i) => {
    const start = 8 * 60 + rnd(32) * 15;
    const extra = rnd(odd) === 0 ? 1 + rnd(14) : 0;
    const length = (4 + rnd(12)) * 15 + extra;
    return { id: `${agency.slice(0, 2).toUpperCase()}-${1000 + i}`, start: hhmm(start), end: hhmm(start + length), location: rnd(29) !== 0, rateCents: [912, 648, 781][rnd(3)]! };
  });
}

export type Reason = "rounding" | "no-location";
export const REASONS: Record<Reason, { title: string; old: string; next: string }> = {
  rounding: { title: "Partial units", old: "Old system rounds any part of 15 minutes up.", next: "New platform counts a part unit only from 8 minutes." },
  "no-location": { title: "Visits with no location", old: "Old system bills them.", next: "New platform holds them: location is a required EVV element." },
};

export type Decision = "adopt-new" | "keep-old";

export function compare(agency: AgencyId, decisions: Partial<Record<Reason, Decision>>) {
  let oldCents = 0;
  let newCents = 0;
  const diffs: Record<Reason, { visits: number; cents: number; examples: string[] }> = {
    rounding: { visits: 0, cents: 0, examples: [] }, "no-location": { visits: 0, cents: 0, examples: [] },
  };
  for (const v of history(agency)) {
    const legacy = Math.ceil((minutes(v.end) - minutes(v.start)) / 15);
    const units = unitsFor(v.start, v.end);
    const note = (reason: Reason, cents: number, text: string) => {
      const d = diffs[reason];
      d.visits++;
      d.cents += cents;
      if (d.examples.length < 3) d.examples.push(text);
    };
    oldCents += legacy * v.rateCents;
    if (!v.location) {
      note("no-location", legacy * v.rateCents, `${v.id}: ${v.start} to ${v.end}, old bills ${legacy} units, new holds it`);
      continue;
    }
    const kept = decisions.rounding === "keep-old" ? legacy : units;
    newCents += kept * v.rateCents;
    if (legacy !== units) note("rounding", (legacy - units) * v.rateCents, `${v.id}: ${v.start} to ${v.end}, old ${legacy} units, new ${units}`);
  }
  return { visits: history(agency).length, oldCents, newCents, diffs };
}

/** Keeping the old behaviour is not offered where it would bill a visit without a required EVV element. */
export const allowed = (reason: Reason, d: Decision) => !(reason === "no-location" && d === "keep-old");
