import type { Settings, Study } from "./types";
import { minutes } from "./dates";

export const START = minutes("2026-11-02 09:00")!; // a Monday

/** One adult chest X-ray that went through every step; tests change only what they are about. */
export function study(i: number, change: Partial<Study> = {}): Study {
  const acquired = START + (i % 28) * 1440;
  return {
    id: `S${i}`, acquired, device: "DR-1", description: "XR Chest PA", age: 60, source: "GP",
    sent: acquired + 1, result: acquired + 5, status: "OK", urgent: false,
    opened: acquired + 100, signed: acquired + 110, reader: "R1", ...change,
  };
}

export const NOT_SENT: Partial<Study> = { sent: null, result: null, status: "", opened: null };
export const NOT_OPENED: Partial<Study> = { opened: null };

export function studies(...groups: [number, Partial<Study>][]): Study[] {
  let i = 0;
  return groups.flatMap(([n, change]) => Array.from({ length: n }, () => study(i++, change)));
}

export function settings(change: Partial<Settings> = {}): Settings {
  const day = START / 1440 | 0;
  return {
    include: "chest", exclude: "lateral, CT", minAge: 16, target: 0.7, reviewDay: day + 28 + 60, windowDays: 28,
    daysAvailable: 5, freezeFrom: null, freezeTo: null, promisedMinutes: 10, displayOpenRate: 0.7, ...change,
  };
}
