import type { Link, Signal } from "./types";

const STEPS: [string, string[]][] = [
  ["Owner's life event", ["life_event"]],
  ["Listed", ["listing"]],
  ["Sold", ["sale", "company_sale"]],
  ["Shared agent", []],
  ["Plans show", ["site_survey", "preapplication", "demolition_permit", "power_request", "water_letter", "rezoning"]],
];

export function chain(signals: Signal[], links: Link[]) {
  return STEPS.map(([label, kinds]) => ({
    label,
    records: label === "Shared agent"
      ? links.flatMap((l) => l.records)
      : signals.filter((s) => s.status === "counted" && kinds.includes(s.kind ?? "")).map((s) => s.id),
  }));
}

export function tally(signals: Signal[]): string {
  const events = signals.filter((s) => s.status === "counted").length;
  if (events === signals.length) return `${events} records, and all of them count.`;
  return `${signals.length} records, but only ${events} ${events === 1 ? "event counts" : "events count"}.`;
}

export function change(previous: number | null, score: number): string {
  if (previous === null) return "";
  if (previous === score) return "Same as last week.";
  return `${score > previous ? "Up" : "Down"} ${Math.abs(score - previous)} from last week's ${previous}.`;
}

/** The same sum as rules.py, written out so that a reader can redo it. */
export function workedOut(signals: Signal[], links: Link[]) {
  const weights = [
    ...signals.filter((s) => s.status === "counted" && s.points).map((s) => ({ from: s.id, points: s.points! })),
    ...links.map((l) => ({ from: "shared agent", points: l.points })),
  ];
  const left = weights.reduce((doubt, w) => doubt * (1 - w.points / 100), 100);
  return {
    sum: ["100", ...weights.map((w) => `${((100 - w.points) / 100).toFixed(2)} (${w.from})`)].join(" × "),
    left: left.toFixed(1),
    score: Math.round(100 - left),
  };
}

export const list = (items: string[]) =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;

/** Where the reader is lives in the address, so back, reload and a shared link all work. No week: not connected yet. */
export type Place = { site: string; week: number | null };

export function placeOf(search: string, sites: string[], lastWeek: number): Place {
  const q = new URLSearchParams(search);
  const site = q.get("site") ?? "";
  const week = q.get("week") ?? "";
  return {
    site: sites.includes(site) ? site : sites[0],
    week: /^\d$/.test(week) && Number(week) <= lastWeek ? Number(week) : null,
  };
}

export const addressOf = ({ site, week }: Place) => `?site=${site}${week === null ? "" : `&week=${week}`}`;
