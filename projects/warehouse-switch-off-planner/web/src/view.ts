import type { Plan, Table, Terms, Total } from "./types";

const DAY = 86_400_000;
const at = (d: string) => Date.parse(`${d}T00:00:00Z`);
export const gap = (from: string, to: string) => Math.round((at(to) - at(from)) / DAY);
export const date = (d: string) => new Date(at(d)).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
export const shortDate = (d: string) => new Date(at(d)).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
export const month = (m: string) => new Date(at(`${m}-01`)).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const num = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 1 });
export const many = (n: number, one: string, more = `${one}s`) => `${num(n)} ${n === 1 ? one : more}`;
export const size = (gb: number) => (gb >= 1000 ? `${num(gb / 1000)} TB` : `${num(gb)} GB`);
export const join = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);

export const needs = (who: string[]) => (who.length === 1 ? "needs" : "need");

export const CONSTRUCT: Record<string, string> = {
  nolock: "NOLOCK hint", top: "TOP", isnull: "ISNULL", getdate: "GETDATE", convert_style: "CONVERT with a date style", temp_table: "temp table",
  merge: "MERGE", apply: "APPLY", pivot: "PIVOT", for_xml: "FOR XML", loop: "WHILE loop", cursor: "cursor", dynamic_sql: "SQL built as text",
  other_server: "query to another server",
};

/** "3 days before", "on the day" or "1 day after" the license renews. */
export function against(t: Total, renewal: string): string {
  const d = gap(t.off, renewal);
  return d === 0 ? "on the day" : `${many(Math.abs(d), "day")} ${d > 0 ? "before" : "after"}`;
}

export type Look = "moves" | "waiting" | "follows" | "agreed" | "lost";
export const look = (t: Table, p: Plan): Look => (p.lost[t.name] ? "lost" : t.fate.state);

/** Share of the way from the first to the last day shown, in percent. */
export function scale(from: string, to: string) {
  const span = Math.max(1, gap(from, to));
  return (d: string) => Math.min(100, Math.max(0, (gap(from, d) / span) * 100));
}

export const latest = (...d: string[]) => d.reduce((a, b) => (a > b ? a : b));

/** Spreadsheets run a cell that starts with one of these, so it gets a quote in front. */
const cell = (v: string | number) => {
  const s = typeof v === "string" && /^[=+\-@\t\r]/.test(v) ? `'${v}` : String(v);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
const STATE = { moves: "moves", waiting: "owner to answer", agreed: "left behind, owner agreed", follows: "left behind with" };

export function csv(p: Plan): string {
  const wave = new Map(p.waves.flatMap((w, i) => w.tables.map((t) => [t, i + 1] as const)));
  const rows = p.tables.map((t) => [t.name, t.area, t.size_gb, t.fate.follows.length ? `${STATE.follows} ${join(t.fate.follows)}` : STATE[t.fate.state],
    wave.get(t.name) ?? "", t.fate.readers.join("; "), t.makers.join("; ")]);
  return [["table", "area", "size_gb", "decision", "wave", "needed_by", "filled_by"], ...rows].map((r) => r.map(cell).join(",")).join("\r\n");
}

function why(x: Table, p: Plan): string {
  if (p.lost[x.name]) return `LEFT OUT BY MISTAKE, ${join(p.lost[x.name])} ${needs(p.lost[x.name])} it in earlier months of the log`;
  const stops = x.fate.stopped.length ? `, only ${join(x.fate.stopped)} ${needs(x.fate.stopped)} it and that stops` : "";
  return (x.fate.follows.length ? `goes with ${join(x.fate.follows)}` : x.fate.state === "agreed" ? "its owner agreed" : "its owner has not answered") + stops;
}

export function scope(p: Plan, t: Terms): string {
  const hard = p.jobs.filter((j) => j.moving && j.constructs.some((c) => p.constructs[c] >= 0.5));
  const left = p.tables.filter((x) => !x.fate.move);
  const lines = [
    "SCOPE OF THE MOVE", "",
    `Goal: the old warehouse is switched off on ${date(p.total.off)}, ${against(p.total, t.renewal)} the license renews on ${date(t.renewal)}.`,
    `Effort: ${num(p.total.days)} engineer-days with ${many(t.engineers, "engineer")}, from ${date(t.start)}. Building ends ${date(p.total.built)}.`,
    `Cost: ${money(p.total.work_cost)} for the work, ${money(p.total.new_cost)} to run the new platform until the switch-off`
      + `${p.total.in_time ? "" : `, ${money(t.license)} for one more license`}. Together ${money(p.total.cost)}.`,
    "", "IN SCOPE",
    `${many(p.total.tables, "table")} (${size(p.total.size_gb)}), ${many(p.total.jobs, "job or view", "jobs and views")}, ${many(p.total.readers, "reader")}.`,
    ...p.waves.map((w, i) => `${i + 1}. ${w.reader}: ${shortDate(w.first)} to ${shortDate(w.last)}, ${many(w.tables.length, "table")}, ${many(w.jobs.length, "job or view", "jobs and views")}`),
    "", "NOT IN SCOPE",
    ...(left.length ? left.map((x) => `${x.name}: ${why(x, p)}`) : ["Nothing is left behind."]),
    "", "REWRITE BY HAND",
    ...(hard.length ? hard.map((j) => `${j.name}: ${join(j.constructs.filter((c) => p.constructs[c] >= 0.5).map((c) => CONSTRUCT[c]))}`) : ["No job needs more than small changes."]),
    "", "WE ASSUME",
    `The query log for ${month(p.window[0])} to ${month(p.window[p.window.length - 1])} shows every reader.${p.log_short ? " It is shorter than a year, so yearly reports can be missing." : ""}`,
    `Both warehouses run side by side for ${many(t.compare_weeks, "week")} after the last wave. Testing adds ${num(t.testing)}% to the work.`,
    ...(t.stopped.length ? [`No longer delivered: ${join(t.stopped)}.`] : []),
    ...Object.keys(p.blind).map((r) => `${r} builds SQL as it runs, so the log cannot show each table it reads. Ask before the switch-off.`),
    ...p.blind_jobs.map((j) => `${j} builds SQL as it runs, so its tables have to be checked by hand.`),
    ...(p.empty_months.length ? [`The log is empty for ${join(p.empty_months.map(month))}.`] : []),
    ...(p.unlisted.length ? [`Named in the SQL but not in the table list, so planned without a size: ${join(p.unlisted)}.`] : []),
    "The days are planning figures, not measurements. Public holidays are not taken out.",
  ];
  return lines.join("\n");
}
