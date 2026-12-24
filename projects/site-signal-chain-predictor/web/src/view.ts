import type { Link, Signal } from "./types";

const STEPS: [string, string[]][] = [
  ["Owner change", ["life_event"]],
  ["Listed", ["listing"]],
  ["Sold", ["sale", "company_sale"]],
  ["One buyer", []],
  ["Plans show", ["site_survey", "preapplication", "demolition_permit", "power_request", "water_letter", "rezoning"]],
];

export function chain(signals: Signal[], links: Link[]) {
  return STEPS.map(([label, kinds]) => ({
    label,
    records: label === "One buyer"
      ? links.flatMap((l) => l.records)
      : signals.filter((s) => s.status === "counted" && kinds.includes(s.kind ?? "")).map((s) => s.id),
  }));
}

export const counted = (signals: Signal[]) => signals.filter((s) => s.status === "counted").length;

export function change(previous: number | null, score: number): string {
  if (previous === null) return "";
  if (previous === score) return "Same as last week";
  return `${score > previous ? "Up" : "Down"} ${Math.abs(score - previous)} from last week's ${previous}`;
}
