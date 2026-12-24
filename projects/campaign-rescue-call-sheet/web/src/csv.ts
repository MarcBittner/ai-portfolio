import { isDate } from "./dates";
import type { Campaign, Lane, Portfolio, Status, Work } from "./types";

const CAMPAIGN = ["campaign", "client", "team", "team_free_hours", "goal", "release_date", "target", "done_so_far", "annual_fee",
  "approval_days", "late_lift", "reported_status", "views_change_pct"] as const;
const LANE = ["platform", "work", "weekly_spend", "weekly_results", "money_left", "money_booked", "weekly_ceiling", "weekly_hours", "must_keep"] as const;
export const COLUMNS = [...CAMPAIGN, ...LANE];
type Column = (typeof COLUMNS)[number];

export const LIMITS = { campaigns: 60, lanes: 7 };
const WORK: Work[] = ["Paid", "Creator", "Content", "Community"];

const quote = (value: string | number) => {
  let s = String(value);
  if (typeof value === "string" && /^['=+\-@\t]/.test(s)) s = `'${s}`;
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
};

export function writeCsv(p: Portfolio): string {
  const rows = p.campaigns.flatMap((c) => c.lanes.map((l) => [
    c.name, c.client, c.team, p.teams.find((t) => t.name === c.team)?.freeHours ?? 0, c.goal, c.release, c.target, c.toDate, c.annualFee,
    c.approvalDays, c.lateLift, c.status, c.viewsTrend,
    l.platform, l.work, l.weeklySpend, l.weeklyActions, l.moneyOpen, l.moneyBooked, l.weeklyCeiling, l.weeklyHours, l.mustKeep ? "yes" : "no",
  ].map(quote).join(",")));
  return [COLUMNS.join(","), ...rows].join("\r\n") + "\r\n";
}

function cells(text: string): { line: number; cells: string[] }[] {
  const first = text.split(/\r?\n/, 1)[0];
  const separator = first.includes("\t") ? "\t" : first.split(";").length > first.split(",").length ? ";" : ",";
  const rows: { line: number; cells: string[] }[] = [];
  let row: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    row.push(cell);
    if (row.some((x) => x.trim())) rows.push({ line: start, cells: row });
    row = []; cell = ""; start = line;
  };
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === "\n") line++;
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (text[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (ch === '"' && !cell) quoted = true;
    else if (ch === separator) { row.push(cell); cell = ""; }
    else if (ch === "\n") endRow();
    else if (ch !== "\r") cell += ch;
  }
  endRow();
  return rows;
}

/** Reads one row per lane. Either everything loads or nothing does, with the lines to fix. */
export function readCsv(text: string, base: Portfolio): { portfolio: Portfolio | null; errors: string[] } {
  const rows = cells(text.replace(/^\ufeff/, ""));
  if (!rows.length) return { portfolio: null, errors: ["There is nothing to read."] };
  const head = rows[0].cells.map((x) => x.trim().toLowerCase());
  const lost = COLUMNS.filter((x) => !head.includes(x));
  if (lost.length) return { portfolio: null, errors: [`line 1: missing column ${lost.join(", ")}`] };
  if (rows.length === 1) return { portfolio: null, errors: ["There are column names but no campaigns under them."] };

  const errors: string[] = [];
  const campaigns: Campaign[] = [];
  const firstLine = new Map<Campaign, number>();
  const teams = new Map<string, { hours: number; line: number }>();

  for (const { line, cells: raw } of rows.slice(1)) {
    const bad = (message: string) => { errors.push(`line ${line}: ${message}`); };
    const str = (column: Column) => {
      const s = (raw[head.indexOf(column)] ?? "").trim().replace(/^'/, "");
      if (!s) bad(`${column} is empty`);
      return s.slice(0, 80);
    };
    const num = (column: Column, min = 0, max = 1e9) => {
      const s = (raw[head.indexOf(column)] ?? "").trim();
      const n = s === "" ? 0 : Number(s.replace(/[$,%\s]/g, ""));
      if (!Number.isFinite(n)) bad(`${column} must be a number, not "${s.slice(0, 30)}"`);
      else if (n < min) bad(`${column} cannot be below ${min}`);
      else if (n > max) bad(`${column} cannot be above ${max.toLocaleString("en-US")}`);
      return n;
    };
    const date = (column: Column) => {
      const s = str(column);
      const us = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s);
      const iso = us ? `${us[3]}-${us[1].padStart(2, "0")}-${us[2].padStart(2, "0")}` : s;
      if (s && !isDate(iso)) bad(`${column} must be a date such as 2027-01-29 or 1/29/2027, not "${s}"`);
      return iso;
    };

    const status = str("reported_status").toLowerCase() as Status;
    if (status && !["green", "amber", "red"].includes(status)) bad("reported_status must be green, amber or red");
    const team = str("team");
    const freeHours = num("team_free_hours", 0, 10000);
    const known = teams.get(team);
    if (!known) teams.set(team, { hours: freeHours, line });
    else if (known.hours !== freeHours) bad(`team_free_hours differs from line ${known.line} for the same team`);

    const work = WORK.find((w) => w.toLowerCase() === str("work").toLowerCase());
    if (!work) bad("work must be Paid, Creator, Content or Community");
    const mustKeep = /^(yes|true|y|1)$/i.test((raw[head.indexOf("must_keep")] ?? "").trim());
    const lane: Omit<Lane, "id"> = {
      platform: str("platform"), work: work ?? "Paid", weeklySpend: num("weekly_spend"), weeklyActions: num("weekly_results"),
      moneyOpen: num("money_left"), moneyBooked: num("money_booked"), weeklyCeiling: num("weekly_ceiling"), weeklyHours: num("weekly_hours", 0, 10000), mustKeep,
    };
    if (work === "Community" && lane.moneyOpen + lane.moneyBooked > 0) bad("Community is unpaid work. Enter boosted posts as Paid");
    if (work !== "Community" && lane.moneyOpen + lane.moneyBooked > 0 && !lane.weeklySpend) {
      bad("the lane has money left but no weekly spend, so its cost is unknown. Enter the pace you expect");
    }

    const fields = {
      name: str("campaign"), client: str("client"), team, goal: str("goal"), release: date("release_date"), target: num("target", 1),
      toDate: num("done_so_far"), annualFee: num("annual_fee"), approvalDays: num("approval_days", 0, 60), lateLift: num("late_lift", 0, 10),
      status, viewsTrend: num("views_change_pct", -100, 100000),
    };
    if (!Number.isInteger(fields.approvalDays)) bad("approval_days must be a whole number");
    let c = campaigns.find((x) => x.name === fields.name && x.client === fields.client);
    if (!c) {
      c = { id: `c${campaigns.length + 1}`, ...fields, lanes: [] };
      campaigns.push(c);
      firstLine.set(c, line);
    } else {
      const names = { goal: "goal", release: "release_date", target: "target", toDate: "done_so_far", annualFee: "annual_fee",
        approvalDays: "approval_days", lateLift: "late_lift", status: "reported_status", viewsTrend: "views_change_pct", team: "team" } as const;
      for (const [key, column] of Object.entries(names) as [keyof typeof names, string][]) {
        if (!Object.is(c[key], fields[key])) bad(`${column} differs from line ${firstLine.get(c)} for the same campaign`);
      }
    }
    if (c.lanes.length === LIMITS.lanes) bad(`a campaign can have at most ${LIMITS.lanes} lanes`);
    else c.lanes.push({ id: `l${c.lanes.length + 1}`, ...lane });
  }
  if (campaigns.length > LIMITS.campaigns) errors.push(`At most ${LIMITS.campaigns} campaigns can be loaded. This has ${campaigns.length}.`);
  if (errors.length) return { portfolio: null, errors };
  return {
    errors,
    portfolio: { callDate: base.callDate, rules: base.rules, campaigns, teams: [...teams].map(([name, t]) => ({ name, freeHours: t.hours })) },
  };
}
