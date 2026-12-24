import { parseDocument } from "yaml";
import {
  ALL_RULES,
  type Contract,
  type CreditTier,
  type HistoryEvent,
  type Level,
  type LevelTerms,
  type Problem,
  type ProviderTerms,
  type ReportRow,
  type RuleId,
  type Side,
  type Ticket,
} from "./types";

export interface Parsed<T> {
  value: T;
  problems: Problem[];
}

export const LEVELS: Level[] = ["P1", "P2", "P3", "P4", "P5"];
const MAX_ROWS = 100_000;

interface Row {
  line: number;
  cells: string[];
}

export function parseCsv(text: string): { header: string[]; rows: Row[]; unclosed: number | null } {
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const first = src.slice(0, src.indexOf("\n") < 0 ? undefined : src.indexOf("\n"));
  const delimiter = [",", ";", "\t"].reduce((a, b) => (first.split(b).length > first.split(a).length ? b : a));
  const all: Row[] = [];
  let cells: string[] = [];
  let cell = "";
  let quoted = false;
  let line = 1;
  let start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim() !== "")) all.push({ line: start, cells: cells.map((c) => c.trim()) });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') cell += c;
      else if (src[i + 1] === '"') {
        cell += '"';
        i++;
      } else quoted = false;
    } else if (c === '"' && cell.trim() === "") {
      cell = "";
      quoted = true;
    } else if (c === delimiter) {
      cells.push(cell);
      cell = "";
    } else if (c === "\n") {
      endRow();
      start = line;
    } else cell += c;
  }
  const unclosed = quoted ? start : null;
  endRow();
  return { header: all[0]?.cells ?? [], rows: all.slice(1), unclosed };
}

const ALIASES: Record<string, string> = {
  documentkey: "number",
  ticket: "number",
  sys_created_on: "at",
  time: "at",
  fieldname: "field",
  newvalue: "new_value",
  value: "new_value",
  user_side: "side",
  clock: "clock_minutes",
  minutes: "clock_minutes",
  sla_met: "met",
};

function columns(source: Problem["source"], text: string, needed: string[]) {
  const problems: Problem[] = [];
  const { header, rows, unclosed } = parseCsv(text);
  const names = header.map((h) => {
    const key = h.toLowerCase().replace(/\s+/g, "_");
    return ALIASES[key] ?? key;
  });
  const missing = needed.filter((n) => !names.includes(n));
  if (missing.length) problems.push({ source, line: 1, message: `The first line must name these columns too: ${missing.join(", ")}.` });
  if (unclosed) problems.push({ source, line: unclosed, message: "A quotation mark opened here is never closed." });
  if (rows.length > MAX_ROWS) problems.push({ source, line: null, message: `More than ${MAX_ROWS} rows. Export one month at a time.` });
  const get = (row: Row, name: string) => row.cells[names.indexOf(name)] ?? "";
  return { rows: problems.length ? [] : rows, get, problems };
}

function parseTime(raw: string): number | null {
  const m = /^(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:\d{2})?$/.exec(raw);
  if (!m) return null;
  const [, date, h, min, s = "00", zone = "Z"] = m;
  const at = Date.parse(`${date}T${h}:${min}:${s}${zone}`);
  // Date.parse rolls 30 February over to March instead of refusing it.
  return Number.isNaN(at) || !realDate(date) || Number(h) > 23 ? null : at;
}

function realDate(date: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
  const at = Date.parse(date + "T00:00:00Z");
  return !Number.isNaN(at) && new Date(at).toISOString().slice(0, 10) === date && date > "2000" && date < "2100";
}

function parseLevel(raw: string): Level | null {
  const m = /^(?:P\s*)?([1-5])(?:\s*-.*)?$/i.exec(raw);
  return m ? (`P${m[1]}` as Level) : null;
}

const STATES: Record<string, string> = {
  "1": "New",
  "2": "In Progress",
  "3": "On Hold",
  "6": "Resolved",
  "7": "Closed",
  "8": "Canceled",
  new: "New",
  "in progress": "In Progress",
  "on hold": "On Hold",
  resolved: "Resolved",
  closed: "Closed",
  canceled: "Canceled",
  cancelled: "Canceled",
};
const HOLD_CODES: Record<string, string> = {
  "1": "Awaiting Caller",
  "3": "Awaiting Problem",
  "4": "Awaiting Vendor",
  "5": "Awaiting Change",
};
const FIELDS = ["short_description", "priority", "state", "hold_reason", "assignment_group", "comments"];
const SIDES = ["caller", "us", "provider"];

export function parseHistory(text: string): Parsed<Map<string, Ticket>> & { ignored: number } {
  const { rows, get, problems } = columns("history", text, ["number", "at", "side", "field", "new_value"]);
  const tickets = new Map<string, Ticket>();
  let ignored = 0;
  for (const row of rows) {
    const number = get(row, "number");
    if (!number) {
      problems.push({ source: "history", line: row.line, message: "No ticket number." });
      continue;
    }
    let ticket = tickets.get(number);
    if (!ticket) tickets.set(number, (ticket = { number, title: "", events: [], unusable: null }));
    const field = get(row, "field").toLowerCase();
    if (!FIELDS.includes(field)) {
      ignored++;
      continue;
    }
    const at = parseTime(get(row, "at"));
    const side = get(row, "side").toLowerCase();
    const raw = get(row, "new_value");
    let value: string | null = raw;
    if (field === "priority") value = parseLevel(raw);
    if (field === "state") value = STATES[raw.toLowerCase()] ?? null;
    if (field === "hold_reason") value = HOLD_CODES[raw] ?? raw;
    const wrong =
      at === null
        ? `time "${get(row, "at")}" is not a date and time like 2026-11-10 17:00:00`
        : !SIDES.includes(side)
          ? `side "${side}" is not caller, us or provider`
          : value === null
            ? `${field} "${raw}" is not known`
            : null;
    if (wrong) {
      problems.push({ source: "history", line: row.line, message: `${number}: ${wrong}.` });
      ticket.unusable ??= `line ${row.line} of its history cannot be read`;
      continue;
    }
    ticket.events.push({
      at: at!,
      user: get(row, "user"),
      side: side as Side,
      field: field as HistoryEvent["field"],
      value: value!,
      line: row.line,
    });
  }
  for (const t of tickets.values()) {
    t.events.sort((a, b) => a.at - b.at || a.line - b.line);
    t.title = t.events.find((e) => e.field === "short_description")?.value ?? "";
    const opened = t.events.find((e) => e.field === "state");
    const level = t.events.find((e) => e.field === "priority");
    if (opened?.value !== "New") t.unusable ??= "its history does not start with the ticket being opened";
    else if (!level || level.at > opened.at) t.unusable ??= "its history does not show the priority it was opened with";
  }
  return { value: tickets, problems, ignored };
}

export function parseReport(text: string): Parsed<ReportRow[]> {
  const { rows, get, problems } = columns("report", text, ["provider", "number", "priority", "clock_minutes", "met"]);
  const seen = new Set<string>();
  const value: ReportRow[] = [];
  for (const row of rows) {
    const number = get(row, "number");
    const level = parseLevel(get(row, "priority"));
    const rawMinutes = get(row, "clock_minutes");
    const minutes = /^\d+(\.\d+)?$/.test(rawMinutes) ? Number(rawMinutes) : null;
    const rawMet = get(row, "met").toLowerCase();
    const met = ["yes", "true", "y", "1"].includes(rawMet) ? true : ["no", "false", "n", "0"].includes(rawMet) ? false : null;
    const wrong = !number
      ? "no ticket number"
      : seen.has(number)
        ? `${number} is already in the report`
        : !level
          ? `${number}: priority must be P1 to P5`
          : minutes === null
            ? `${number}: clock_minutes must be a number`
            : met === null
              ? `${number}: met must be yes or no`
              : null;
    if (wrong) {
      problems.push({ source: "report", line: row.line, message: `${wrong[0].toUpperCase()}${wrong.slice(1)}. The row is left out.` });
      continue;
    }
    seen.add(number);
    value.push({ provider: get(row, "provider"), number, level: level!, minutes: minutes!, met: met! });
  }
  return { value, problems };
}

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
type Dict = Record<string, unknown>;

class Wrong extends Error {}
const fail = (path: string, need: string): never => {
  throw new Wrong(`${path} must be ${need}.`);
};
const isDict = (v: unknown): v is Dict => typeof v === "object" && v !== null && !Array.isArray(v);

function dict(v: unknown, path: string): Dict {
  return isDict(v) ? v : fail(path, "a block of settings");
}
function str(v: unknown, path: string): string {
  return typeof v === "string" && v.trim() ? v.trim() : fail(path, "a text");
}
function num(v: unknown, path: string, min: number, max: number): number {
  return typeof v === "number" && v >= min && v <= max ? v : fail(path, `a number from ${min} to ${max}`);
}
function whole(v: unknown, path: string, min: number, max: number): number {
  return Number.isInteger(num(v, path, min, max)) ? (v as number) : fail(path, "a whole number");
}
function list(v: unknown, path: string): unknown[] {
  return Array.isArray(v) ? v : fail(path, "a list");
}
function date(v: unknown, path: string): string {
  return typeof v === "string" && realDate(v) ? v : fail(path, "a date like 2026-12-03");
}
function minuteOfDay(v: unknown, path: string): number {
  const m = /^(\d{2}):(\d{2})$/.exec(String(v));
  const minute = m ? Number(m[1]) * 60 + Number(m[2]) : -1;
  return m && Number(m[2]) < 60 && minute <= 1440 ? minute : fail(path, 'a time like "08:00"');
}

function readLevel(raw: unknown, path: string): LevelTerms {
  const d = dict(raw, path);
  const credits: CreditTier[] = list(d.credits ?? [], `${path}.credits`).map((t, i) => {
    const tier = dict(t, `${path}.credits[${i + 1}]`);
    return {
      below: num(tier.below, `${path}.credits[${i + 1}].below`, 0, 100),
      percent: num(tier.percent, `${path}.credits[${i + 1}].percent`, 0, 100),
    };
  });
  if (d.clock !== "24x7" && d.clock !== "business") fail(`${path}.clock`, "24x7 or business");
  return {
    hours: num(d.hours, `${path}.hours`, 0.1, 10_000),
    allDay: d.clock === "24x7",
    credits: credits.sort((a, b) => a.below - b.below),
  };
}

function readProvider(raw: unknown, index: number, timezone: string): ProviderTerms {
  const d = dict(raw, `providers[${index}]`);
  const name = str(d.name, `providers[${index}].name`);
  const hours = dict(d.service_hours, `${name}: service_hours`);
  const days = list(hours.days, `${name}: service_hours.days`).map((x) => DAYS.indexOf(String(x)));
  if (!days.length || days.includes(-1)) fail(`${name}: service_hours.days`, "a list of Mon, Tue, Wed, Thu, Fri, Sat, Sun");
  const fromMinute = minuteOfDay(hours.from, `${name}: service_hours.from`);
  const toMinute = minuteOfDay(hours.to, `${name}: service_hours.to`);
  if (toMinute <= fromMinute) fail(`${name}: service_hours`, "hours that end after they start");
  const levels: ProviderTerms["levels"] = {};
  for (const [key, value] of Object.entries(dict(d.levels, `${name}: levels`))) {
    if (!LEVELS.includes(key as Level)) fail(`${name}: levels.${key}`, "one of P1 to P5");
    levels[key as Level] = readLevel(value, `${name}: levels.${key}`);
  }
  if (!Object.keys(levels).length) fail(`${name}: levels`, "at least one priority");
  const failed: ProviderTerms["failedMonthsBefore"] = {};
  for (const [key, value] of Object.entries(dict(d.failed_months_before ?? {}, `${name}: failed_months_before`))) {
    failed[key as Level] = whole(value, `${name}: failed_months_before.${key}`, 0, 5);
  }
  const clauses: ProviderTerms["clauses"] = {};
  for (const [key, value] of Object.entries(dict(d.clauses ?? {}, `${name}: clauses`))) {
    if (!ALL_RULES.includes(key as RuleId)) fail(`${name}: clauses.${key}`, `one of ${ALL_RULES.join(", ")}`);
    clauses[key as RuleId] = String(value);
  }
  const low = d.low_volume == null ? null : dict(d.low_volume, `${name}: low_volume`);
  const groups = list(d.groups, `${name}: groups`).map((g) => str(g, `${name}: groups`));
  if (!groups.length) fail(`${name}: groups`, "a list with at least one assignment group");
  return {
    name,
    service: typeof d.service === "string" ? d.service : "",
    groups,
    monthlyFee: num(d.monthly_fee, `${name}: monthly_fee`, 0, 1e9),
    capPercent: num(d.credit_cap_percent ?? 100, `${name}: credit_cap_percent`, 0, 100),
    reportReceived: date(d.report_received, `${name}: report_received`),
    disputeDays: whole(d.dispute_days, `${name}: dispute_days`, 0, 250),
    calendar: {
      timezone,
      days,
      fromMinute,
      toMinute,
      holidays: new Set(list(d.holidays ?? [], `${name}: holidays`).map((h) => date(h, `${name}: holidays`))),
    },
    pauseReasons: list(d.pause_reasons ?? [], `${name}: pause_reasons`).map((r) => str(r, `${name}: pause_reasons`)),
    reopenDays: whole(d.reopen_days ?? 0, `${name}: reopen_days`, 0, 60),
    lowVolume: low && {
      below: whole(low.below, `${name}: low_volume.below`, 0, 10_000),
      missesAllowed: whole(low.misses_allowed, `${name}: low_volume.misses_allowed`, 0, 1_000),
    },
    levels,
    failedMonthsBefore: failed,
    planAfter: d.plan_after == null ? null : whole(d.plan_after, `${name}: plan_after`, 1, 6),
    clauses,
  };
}

export function parseContract(text: string): Parsed<Contract | null> {
  const none = (message: string, line: number | null = null) => ({
    value: null,
    problems: [{ source: "contract" as const, line, message }],
  });
  const doc = parseDocument(text, { maxAliasCount: 20 } as never);
  if (doc.errors.length) return none(doc.errors[0].message.split("\n")[0], doc.errors[0].linePos?.[0].line ?? null);
  try {
    const d = dict(doc.toJS({ maxAliasCount: 20 }), "The contract");
    const month = String(d.month);
    if (!/^20\d{2}-(0[1-9]|1[0-2])$/.test(month)) fail("month", "a month like 2026-11");
    const timezone = str(d.timezone, "timezone");
    try {
      new Intl.DateTimeFormat("en-US", { timeZone: timezone });
    } catch {
      fail("timezone", "a zone name like America/Los_Angeles");
    }
    const currency = str(d.currency ?? "USD", "currency").toUpperCase();
    if (!/^[A-Z]{3}$/.test(currency)) fail("currency", "a three letter code like USD");
    const providers = list(d.providers, "providers").map((p, i) => readProvider(p, i + 1, timezone));
    if (!providers.length) fail("providers", "a list with at least one provider");
    if (new Set(providers.map((p) => p.name)).size < providers.length) fail("providers", "a list without the same name twice");
    const groups = providers.flatMap((p) => p.groups);
    if (new Set(groups).size < groups.length) fail("groups", "different for each provider, no group may appear twice");
    return { value: { month, timezone, currency, providers }, problems: [] };
  } catch (e) {
    return none(e instanceof Wrong ? e.message : `The contract cannot be read: ${(e as Error).message}`);
  }
}
