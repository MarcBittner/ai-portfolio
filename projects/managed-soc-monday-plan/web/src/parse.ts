import { clock, DAY, isoDate, MINUTE, mondayOf, toUtc, wallClock } from "./time.ts";
import { HOME_ZONE, SEVERITIES } from "./types.ts";
import type { Alert, Book, Client, Shift } from "./types.ts";

export interface Texts {
  alerts: string;
  clients: string;
  roster: string;
}

export type TextName = keyof Texts;

export const LIMITS = { alerts: 5000, clients: 60, roster: 24, characters: 1_500_000 };

export const COLUMNS: Record<TextName, { need: string[]; may: string[] }> = {
  alerts: { need: ["id", "client", "opened", "severity", "rule", "entity", "minutes"], may: ["outcome", "picked_up"] },
  clients: {
    need: ["client", "status", "handling", "monthly_fee", "platform_cost", "target_pct", "critical_min", "high_min", "medium_min", "low_min"],
    may: ["renewal"],
  },
  roster: { need: ["shift", "site", "us_based", "time_zone", "start", "hours", "days", "heads", "hourly_cost"], may: [] },
};

export interface Fault {
  table: TextName;
  line: number;
  text: string;
}

/** Rows of a comma, semicolon or tab separated text, quotes honoured, each with the line it starts on. */
export function rows(text: string): { line: number; cells: string[] }[] {
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const head = clean.slice(0, clean.indexOf("\n") < 0 ? undefined : clean.indexOf("\n"));
  const mark = ["\t", ";", ","].find((m) => head.includes(m)) ?? ",";
  const out: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let cell = "";
  let quoted = false;
  let line = 1;
  let from = 1;
  const endRow = () => {
    cells.push(cell.trim());
    if (cells.some(Boolean)) out.push({ line: from, cells });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < clean.length; i++) {
    const c = clean[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && clean[i + 1] === '"') cell += clean[++i];
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell.trim()) {
      quoted = true;
      cell = "";
    } else if (c === mark) {
      cells.push(cell.trim());
      cell = "";
    } else if (c === "\n") {
      endRow();
      from = line;
    } else cell += c;
  }
  endRow();
  return out;
}

const cut = (s: string) => (s.length > 40 ? `${s.slice(0, 40)}...` : s);

class Reader {
  faults: Fault[] = [];
  line = 0;
  private cells: string[] = [];
  private at = new Map<string, number>();
  readonly table: TextName;

  constructor(table: TextName) {
    this.table = table;
  }

  fault(text: string, line = this.line) {
    this.faults.push({ table: this.table, line, text });
  }

  each(text: string, use: () => void) {
    if (text.length > LIMITS.characters) return this.fault("This text is too long. Load one week of alerts at a time.", 1);
    const all = rows(text);
    if (!all.length) return this.fault("This table is empty.", 1);
    const names = all[0].cells.map((c) => c.toLowerCase().replace(/[\s-]+/g, "_"));
    this.at = new Map(names.map((n, i) => [n, i]));
    const missing = COLUMNS[this.table].need.filter((n) => !this.at.has(n));
    if (missing.length) return this.fault(`The first line must name the columns. Missing: ${missing.join(", ")}.`, 1);
    if (all.length === 1) return this.fault("There are column names but no rows under them.", 1);
    const most = LIMITS[this.table];
    if (all.length - 1 > most) return this.fault(`${all.length - 1} rows are too many. The most is ${most}.`, 1);
    for (const row of all.slice(1)) {
      this.line = row.line;
      this.cells = row.cells;
      use();
    }
  }

  text(name: string): string {
    return this.cells[this.at.get(name) ?? -1] ?? "";
  }

  need(name: string): string {
    const value = this.text(name);
    if (!value) this.fault(`${name} is empty.`);
    return value;
  }

  number(name: string, low: number, high: number, whole = false): number {
    const raw = this.text(name);
    const value = Number(raw.replace(/[$,%\s]/g, "") || NaN);
    if (!(value >= low && value <= high) || (whole && !Number.isInteger(value))) {
      this.fault(`${name} is "${cut(raw)}". It must be a ${whole ? "whole " : ""}number from ${low} to ${high}.`);
      return low;
    }
    return value;
  }

  oneOf(name: string, choices: readonly string[]): number {
    const raw = this.text(name);
    const found = choices.findIndex((c) => c.toLowerCase() === raw.toLowerCase());
    if (found < 0) this.fault(`${name} is "${cut(raw)}". Use ${choices.slice(0, -1).join(", ")} or ${choices.at(-1)}.`);
    return Math.max(found, 0);
  }

  instant(name: string): number | null {
    const raw = this.text(name);
    const m = /^(\d{4}-\d\d-\d\d)[T ](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?$/.exec(raw);
    const day = m && Date.parse(`${m[1]}T00:00:00Z`);
    if (!m || Number.isNaN(day) || isoDate(day!) !== m[1] || Number(m[2]) > 23 || Number(m[3]) > 59) {
      this.fault(`${name} is "${cut(raw)}". Use 2026-11-02 06:12 for Eastern time, or add Z or an offset.`);
      return null;
    }
    const minutes = Number(m[2]) * 60 + Number(m[3]) + Number(m[4] ?? 0) / 60;
    if (!m[5]) return toUtc(m[1], minutes, HOME_ZONE);
    const sign = m[5] === "Z" ? 0 : m[5][0] === "-" ? -1 : 1;
    const digits = m[5].replace(/\D/g, "").padEnd(4, "0");
    return day! + (minutes - sign * (Number(digits.slice(0, 2)) * 60 + Number(digits.slice(2)))) * MINUTE;
  }
}

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function readDays(raw: string): boolean[] | null {
  const out = new Array<boolean>(7).fill(false);
  const parts = raw.toLowerCase().split(/[\s,/+]+/).filter(Boolean);
  if (!parts.length) return null;
  for (const part of parts) {
    const ends = part.split("-").map((d) => DAYS.indexOf(d.slice(0, 3)));
    if (ends.length > 2 || ends.includes(-1)) return null;
    const last = ends.at(-1)!;
    for (let d = ends[0]; ; d = (d + 1) % 7) {
      out[d] = true;
      if (d === last) break;
    }
  }
  return out;
}

function readClients(text: string): { clients: Client[]; faults: Fault[] } {
  const r = new Reader("clients");
  const clients: Client[] = [];
  const seen = new Set<string>();
  r.each(text, () => {
    const name = r.need("client");
    if (seen.has(name)) r.fault(`${cut(name)} is listed twice.`);
    seen.add(name);
    const fee = r.number("monthly_fee", 0, 10_000_000);
    const renewal = r.text("renewal");
    if (renewal && (!/^\d{4}-\d\d-\d\d$/.test(renewal) || Number.isNaN(Date.parse(renewal)))) r.fault(`renewal is "${cut(renewal)}". Use a date such as 2027-01-31.`);
    clients.push({
      name, fee, renewal,
      planned: r.oneOf("status", ["live", "cutover"]) === 1,
      usOnly: r.oneOf("handling", ["any site", "US only"]) === 1,
      platformCost: r.number("platform_cost", 0, 10_000_000),
      target: r.number("target_pct", 0, 100),
      sla: [r.number("critical_min", 1, 10_080), r.number("high_min", 1, 10_080), r.number("medium_min", 1, 10_080), r.number("low_min", 1, 10_080)],
    });
  });
  if (!r.faults.length && !clients.some((c) => !c.planned)) r.fault("At least one client must have the status live.", 1);
  return { clients, faults: r.faults };
}

function readRoster(text: string): { shifts: Shift[]; faults: Fault[] } {
  const r = new Reader("roster");
  const shifts: Shift[] = [];
  r.each(text, () => {
    const zone = r.need("time_zone");
    try {
      if (zone) new Intl.DateTimeFormat("en-US", { timeZone: zone });
    } catch {
      r.fault(`time_zone is "${cut(zone)}". Use a name such as America/New_York or Asia/Kolkata.`);
    }
    const start = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(r.text("start"));
    if (!start) r.fault(`start is "${cut(r.text("start"))}". Use the site's own clock, such as 08:30.`);
    const days = readDays(r.text("days"));
    if (!days) r.fault(`days is "${cut(r.text("days"))}". Use Mon-Fri, or Mon Wed Fri.`);
    shifts.push({
      name: r.need("shift"), site: r.need("site"), zone,
      us: r.oneOf("us_based", ["no", "yes"]) === 1,
      start: start ? Number(start[1]) * 60 + Number(start[2]) : 0,
      hours: r.number("hours", 1, 12),
      days: days ?? new Array(7).fill(false),
      heads: r.number("heads", 0, 50, true),
      rate: r.number("hourly_cost", 0, 1000),
    });
  });
  if (!r.faults.length && !shifts.some((s) => s.heads)) r.fault("Nobody is on the roster. Set heads to 1 or more on a shift.", 1);
  return { shifts, faults: r.faults };
}

function readAlerts(text: string, clients: Client[]): { alerts: Alert[]; logWeek: string; faults: Fault[] } {
  const r = new Reader("alerts");
  const alerts: Alert[] = [];
  const known = new Map(clients.map((c) => [c.name.toLowerCase(), c.name]));
  const seen = new Set<string>();
  let logWeek = "";
  r.each(text, () => {
    const id = r.need("id");
    if (id && seen.has(id)) r.fault(`Alert ${cut(id)} is listed twice.`);
    seen.add(id);
    const raw = r.need("client");
    const client = known.get(raw.toLowerCase());
    if (raw && !client) r.fault(`${cut(raw)} is not in the client table.`);
    const opened = r.instant("opened");
    const severity = r.oneOf("severity", SEVERITIES);
    const minutes = r.number("minutes", 0.1, 1440);
    const outcome = r.text("outcome").toLowerCase();
    if (outcome && outcome !== "incident" && outcome !== "benign") r.fault(`outcome is "${cut(outcome)}". Use incident or benign, or leave it empty.`);
    const pickedUp = r.text("picked_up") ? r.instant("picked_up") : null;
    if (opened === null) return;
    if (pickedUp !== null && pickedUp < opened) r.fault("picked_up is before opened.");
    const wall = wallClock(opened, HOME_ZONE);
    const week = mondayOf(isoDate(wall));
    if (!logWeek) logWeek = week;
    if (week !== logWeek) return r.fault(`This alert is in the week of ${week}, the first one is in the week of ${logWeek}. Load one Monday to Sunday week.`);
    alerts.push({
      id, client: client ?? raw, opened, severity, minutes, pickedUp, rule: r.need("rule"), entity: r.need("entity"),
      wall: (wall - Date.parse(`${logWeek}T00:00:00Z`)) / MINUTE, incident: outcome === "incident",
    });
  });
  return { alerts, logWeek, faults: r.faults };
}

export function readBook(texts: Texts): { book: Book | null; faults: Fault[] } {
  const c = readClients(texts.clients);
  const s = readRoster(texts.roster);
  const a = readAlerts(texts.alerts, c.clients);
  const faults = [...a.faults, ...c.faults, ...s.faults];
  if (faults.length) return { book: null, faults };
  return { book: { logWeek: a.logWeek, alerts: a.alerts, clients: c.clients, shifts: s.shifts }, faults };
}

/** Eastern wall time as the alert table writes it. */
export function writeTime(utc: number): string {
  const wall = wallClock(utc, HOME_ZONE);
  return `${isoDate(wall)} ${clock(Math.floor((wall % DAY) / MINUTE))}`;
}


const field = (s: string | number) => (/[",;\t\n]/.test(String(s)) ? `"${String(s).replaceAll('"', '""')}"` : String(s));

export function writeClients(clients: Client[]): string {
  const head = [...COLUMNS.clients.need, ...COLUMNS.clients.may].join(",");
  const lines = clients.map((c) =>
    [c.name, c.planned ? "cutover" : "live", c.usOnly ? "US only" : "any site", c.fee, c.platformCost, c.target, ...c.sla, c.renewal].map(field).join(","));
  return [head, ...lines].join("\n") + "\n";
}
