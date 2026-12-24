import type { Engagement, Kind, Option, Plan, Row, Schedule, Verdict } from "./types";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const day = (iso: string | null) => (iso ? `${+iso.slice(8, 10)} ${MONTHS[+iso.slice(5, 7) - 1]}` : "never");
export const money = (n: number) => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const hours = (n: number) => `${Math.round(n * 10) / 10} h`;

export function weekStart(start: string, week: number): string {
  const d = new Date(`${start}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 7 * (week - 1));
  return d.toISOString().slice(0, 10);
}

export const KIND: Record<Kind, string> = {
  presales: "Presales", implementation: "Implementation", expansion: "Expansion", product: "Product features",
};
export const VERDICT: Record<Verdict, string> = {
  yes: "Yes", yes_if: "Yes, if", later: "Later", not_worth: "Not worth it", no: "No",
};
export const optionName = (key: string, owner: string) =>
  key === "asked" ? (owner ? `As asked: ${owner}, first` : "As asked: before all else") : key === "best" ? "Recommended" : "Nobody moves";

/** Short block label: first word, or the first two when another customer starts the same way. */
export function shortNames(groups: Pick<Engagement, "id" | "customer" | "title" | "kind">[]): Record<string, string> {
  const base = groups.map((g) => (g.kind === "product" ? g.title : g.customer).split(" ")[0]);
  return Object.fromEntries(groups.map((g, i) => {
    const twin = base.filter((b) => b === base[i]).length > 1;
    return [g.id, twin ? `${base[i]} ${g.title.split(" ")[0].toLowerCase()}` : base[i]];
  }));
}

export interface DateLine { row: Row; before: Row | undefined; state: "new" | "broken" | "slips" | "tight" | "ok"; text: string }

/** One line per piece of work: what happens to its date in the shown plan, against today's plan. */
export function dateLines(shown: Schedule, today: Schedule): DateLine[] {
  const was = Object.fromEntries(today.engagements.map((g) => [g.id, g]));
  return shown.engagements.map((row) => {
    const before = was[row.id];
    const state = row.windows_late ? (row.promised ? "broken" : "slips") : !before ? "new" : row.promised && row.slack_weeks === 0 ? "tight" : "ok";
    let text = "";
    if (row.blocked.length) text = row.blocked.join("; ");
    else if (row.windows_late) text = `${row.date_type === "renewal" ? `moves to ${day(row.lands_on)}` : `ready ${day(row.finish)}, ${row.windows_late} week${row.windows_late > 1 ? "s" : ""} late`}. ${row.why.replace(/^./, (c) => c.toUpperCase())}`;
    else text = row.slack_weeks === 0 ? "met, no spare week" : `met, ${row.slack_weeks} week${row.slack_weeks === 1 ? "" : "s"} spare`;
    return { row, before, state, text };
  });
}

export const missing = (o: Option, agreed: string[]) => o.broken.filter((b) => !agreed.includes(b.id));

export function newId(plan: Plan, name: string): string {
  const stem = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 45) || "ask";
  const used = new Set([...plan.committed, ...plan.asks].map((g) => g.id));
  let id = stem;
  for (let n = 2; used.has(id); n++) id = `${stem}-${n}`;
  return id;
}

export const skillsOf = (plan: Plan) => [...new Set([
  ...plan.engineers.flatMap((e) => [...e.lead, ...e.learning]),
  ...[...plan.committed, ...plan.asks].flatMap((g) => g.packages.map((p) => p.skill))])].sort();
