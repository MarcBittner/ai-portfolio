import type { Ask, Example, FactType, Numbers } from "./types";

export interface Page { ask: string; replayed: boolean; opened: string | null; stops: string[]; numbers: Numbers }

export const NUMBER_FIELDS: { key: string; label: string; step: number }[] = [
  { key: "people", label: "People on the team", step: 1 },
  { key: "case_hours", label: "Hours each spends on cases, a week", step: 1 },
  { key: "growth", label: "Growth of cases a month, %", step: 1 },
  { key: "tolerance", label: "Wrong actions you accept, %", step: 0.5 },
  { key: "approve_minutes", label: "Minutes to approve one case", step: 0.5 },
  { key: "fix_minutes", label: "Minutes to fix a wrong action", step: 5 },
  { key: "hire_cost", label: "Cost of the hire a year, $", step: 1000 },
  { key: "build_days", label: "Days to build the tool", step: 1 },
  { key: "upkeep_hours", label: "Hours of upkeep a week", step: 1 },
];
const KEYS = [...NUMBER_FIELDS.map((f) => f.key), "limit"];

export const startPage = (ask: string): Page => ({ ask, replayed: false, opened: null, stops: [], numbers: {} });

/** The page's whole state fits in its address, so a reload or a shared link shows the same decision. */
export function toQuery(page: Page): string {
  const q = new URLSearchParams({ ask: page.ask });
  if (page.replayed) q.set("replayed", "1");
  if (page.stops.length) q.set("stops", page.stops.join("."));
  if (page.opened) q.set("opened", page.opened);
  for (const key of KEYS) if (page.numbers[key] !== undefined) q.set(key, String(page.numbers[key]));
  return `?${q}`;
}

export function fromQuery(search: string, asks: Ask[]): Page {
  const q = new URLSearchParams(search);
  const known = asks.find((a) => a.id === q.get("ask"));
  if (!known) return startPage(asks[0].id);
  const numbers: Numbers = {};
  for (const key of KEYS) { const v = q.get(key); if (v !== null) numbers[key] = v; }
  return {
    ask: known.id, replayed: q.get("replayed") === "1", opened: q.get("opened") || null,
    stops: (q.get("stops") ?? "").split(".").filter(Boolean), numbers,
  };
}

const one = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
export const num = (v: number) => one.format(Math.abs(v) < 0.05 ? 0 : v);
export const hours = (v: number) => `${num(v)} h`;
export const money = (v: number) => `$${Math.round(v).toLocaleString("en-US")}`;
export const percent = (v: number) => `${num(v * 100)}%`;

export function weekNames(weeks: number[]): string {
  if (weeks.length === 0) return "no weeks";
  if (weeks.length === 1) return `week ${weeks[0]}`;
  if (weeks.length === 2) return `weeks ${weeks[0]} and ${weeks[1]}`;
  return `weeks ${weeks[0]} to ${weeks[weeks.length - 1]}`;
}

export const replayLabel = (tool: string, weeks: number[]) => `Replay the ${tool} on ${weekNames(weeks)}`;
export const openLabel = (weeks: number[]) => `Open ${weekNames(weeks)}`;

export const factLabel = (name: string) => name.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

/** The facts of a case in one line: numbers always, yes/no facts only when they are yes. */
export function factLine(example: Pick<Example, "facts">, types: Record<string, FactType>): string {
  return Object.entries(example.facts).flatMap(([name, value]) => {
    const label = factLabel(name).toLowerCase();
    if (types[name] === "flag") return value ? [label] : [];
    return [types[name] === "money" ? `${label} ${money(Number(value))}` : `${label} ${Number(value).toLocaleString("en-US")}`];
  }).join(", ");
}

/** A small log in the right columns: two weeks, one difference the first rule gets wrong. */
export function smallLog(ask: Ask): string {
  const rows = ask.id === "adops"
    ? ["1,Make-good request,20,Clicks came in low,900,1000,700,0,no,credit", "1,Make-good request,15,Please check our numbers,600,500,520,0,no,none",
      "1,Campaign reporting,300,,,,,,,", "2,Make-good request,25,We are short on clicks,1200,800,500,0,yes,none", "2,Campaign reporting,320,,,,,,,"]
    : ["1,Refund request,12,Please refund my plan,49,2,0,no,no,no,refund", "1,Refund request,15,I forgot to cancel,99,5,1,no,no,no,refund",
      "1,Refund request,30,My bank has the charge too,49,4,0,yes,no,no,decline", "1,Sending domain setup,240,,,,,,,,",
      "2,Refund request,14,Refund please,49,1,0,no,no,no,refund", "2,Sending domain setup,260,,,,,,,,"];
  return [ask.columns.join(","), ...rows].join("\n");
}
