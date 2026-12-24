import type { Ring, Row, Summary } from "./types";

export const NIGHTS = [
  { evening: "2027-03-11", label: "Thu 11 March, an ordinary night" },
  { evening: "2027-03-13", label: "Sat 13 March, clocks go forward" },
  { evening: "2027-03-14", label: "Sun 14 March, the night after" },
];

const minutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3));

/** The hours the track has to show, so that every asked and every real ring fits with some room. */
export function axis(rows: Row[]): { from: number; to: number } {
  const all = rows.flatMap((r) => r.rings).flatMap((r) => [r.promised, r.actual]).filter((t): t is string => t !== null).map(minutes);
  if (all.length === 0) return { from: 5, to: 9 };
  const from = Math.max(0, Math.floor((Math.min(...all) - 20) / 60));
  const to = Math.min(24, Math.ceil((Math.max(...all) + 20) / 60));
  return { from, to: Math.max(to, from + 4) };
}

export function position(time: string, a: { from: number; to: number }): number {
  return ((minutes(time) / 60 - a.from) / (a.to - a.from)) * 100;
}

export function short(ring: Ring): string {
  switch (ring.verdict) {
    case "ON_TIME":
      return "On time";
    case "SILENT":
      return "Will not ring";
    case "UNWANTED":
      return "Rings, should be silent";
    case "LATE":
      return `${ring.minutesOff} min late`;
    case "EARLY":
      return `${-ring.minutesOff} min early`;
  }
}

const RANK = { WRONG: 0, COVERED: 1, RIGHT: 2, NOTHING_DUE: 3 };

export function worstFirst(rows: Row[]): string[] {
  const off = (r: Row) => Math.max(0, ...r.rings.map((x) => (x.verdict === "SILENT" ? 999 : Math.abs(x.minutesOff))));
  return [...rows].sort((a, b) => RANK[a.state] - RANK[b.state] || off(b) - off(a) || a.thing.localeCompare(b.thing)).map((r) => r.thing);
}

export function headline(s: Summary, morning: string): string {
  if (s.due === 0) return `No wake-up is due on ${morning}.`;
  if (s.wrong === 0) {
    const phones = s.covered === 0 ? "" : ` ${s.covered} of them ${s.covered === 1 ? "has" : "have"} a phone alert standing in.`;
    return `Every one of the ${s.due} wake-ups on ${morning} is taken care of.${phones}`;
  }
  return `${s.wrong} of ${s.due} wake-ups will go wrong on ${morning}.`;
}

export function nextDay(evening: string): string {
  const d = new Date(`${evening}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

export function dayName(date: string): string {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
}
