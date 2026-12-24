import { parseTime, hhmm } from "./time";
import { tidy } from "./plan";
import { DAYS, type Shift, type Store } from "./types";
import { hoursOf } from "./week";

export const MAX_STORES = 24;
const MAX_ROWS = 5000;

export interface Imported<T> { value: T | null; errors: string[] }

const ROSTER = ["store", "day", "start", "end", "people"];
const STORES = ["store", "format", "access", "last_out", "open", "close", "sunday_open", "sunday_close", "readers", "units_on_hand", "units_sold",
  "delivery_units", "delivery_days", "delivery_at", "online_orders", "carrier_cutoff", "visitors", "wage", "min_shift_hours", "accuracy_drift",
  "stockroom_factor", "notice_days", "count_days"];

const cell = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
const lines = (rows: (string | number)[][]) => rows.map((r) => r.map(cell).join(",")).join("\n") + "\n";
const dayList = (on: boolean[]) => DAYS.filter((_, i) => on[i]).join(" ");

export const rosterCsv = (stores: Pick<Store, "name" | "shifts">[]) =>
  lines([ROSTER, ...stores.flatMap((s) => s.shifts.map((x) => [s.name, DAYS[x.day], hhmm(x.start), hhmm(x.end), x.people]))]);

export const storesCsv = (stores: Store[]) =>
  lines([STORES, ...stores.map((s) => [s.name, s.format, hhmm(s.access), hhmm(s.lastOut), hhmm(s.open), hhmm(s.close),
    s.sunday ? hhmm(s.sunday.open) : "", s.sunday ? hhmm(s.sunday.close) : "", s.readers, s.unitsOnHand, s.unitsSold, s.deliveryUnits,
    dayList(s.deliveryDays), hhmm(s.deliveryAt), s.onlineOrders, hhmm(s.cutoff), s.visitors, s.wage, s.minShift / 2, s.drift, s.stockroom,
    s.noticeDays, dayList(s.countDays)])]);

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [[]];
  let field = "";
  let quoted = false;
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const end = () => { rows[rows.length - 1].push(field.trim()); field = ""; };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c !== '"') field += c;
      else if (src[i + 1] === '"') { field += '"'; i++; } else quoted = false;
    } else if (c === '"' && !field.trim()) { quoted = true; field = ""; }
    else if (c === "," || c === "\t") end();
    else if (c === "\n") { end(); rows.push([]); }
    else field += c;
  }
  end();
  return rows;
}

function table(text: string, columns: string[]): { rows: { line: number; get: (c: string) => string }[]; errors: string[] } {
  const all = parseCsv(text).map((cells, i) => ({ cells, line: i + 1 })).filter((r) => r.cells.some((c) => c));
  if (all.length < 2) return { rows: [], errors: [`Nothing to read. The first line must be: ${columns.join(", ")}`] };
  const head = all[0].cells.map((c) => c.toLowerCase());
  const missing = columns.filter((c) => !head.includes(c));
  if (missing.length) return { rows: [], errors: [`Missing column${missing.length > 1 ? "s" : ""}: ${missing.join(", ")}`] };
  if (all.length > MAX_ROWS) return { rows: [], errors: [`${all.length - 1} rows is more than this tool takes (${MAX_ROWS}).`] };
  return { rows: all.slice(1).map((r) => ({ line: r.line, get: (c) => r.cells[head.indexOf(c)] ?? "" })), errors: [] };
}

const clip = (s: string) => (s.length > 40 ? s.slice(0, 40) + "..." : s);
const dayIndex = (text: string) => DAYS.findIndex((d) => d.toLowerCase() === text.trim().slice(0, 3).toLowerCase());

/** Replaces the roster of every store named in the file. One bad line and nothing is taken. */
export function readRoster(text: string, stores: Store[]): Imported<Store[]> {
  const { rows, errors } = table(text, ROSTER);
  const found = new Map<string, Shift[]>();
  for (const { line, get } of rows) {
    const fail = (why: string) => void errors.push(`Line ${line}: ${why}`);
    const store = stores.find((s) => s.name.toLowerCase() === get("store").toLowerCase());
    if (!store) { fail(`no store is called "${clip(get("store"))}"`); continue; }
    const day = dayIndex(get("day"));
    if (day < 0) { fail(`"${clip(get("day"))}" is not a day`); continue; }
    const shift = { day, start: parseTime(get("start")) ?? -1, end: parseTime(get("end")) ?? -1, people: Number(get("people")) };
    const why = shiftProblem(store, shift);
    if (why) { fail(why); continue; }
    found.set(store.name, [...(found.get(store.name) ?? []), shift]);
  }
  if (errors.length) return { value: null, errors };
  return { value: stores.map((s) => (found.has(s.name) ? { ...s, shifts: merge(found.get(s.name)!) } : s)), errors };
}

export function merge(shifts: Shift[]): Shift[] {
  const out: Shift[] = [];
  for (const s of shifts) {
    const same = out.find((x) => x.day === s.day && x.start === s.start && x.end === s.end);
    if (same) same.people += s.people;
    else out.push({ ...s });
  }
  return tidy(out);
}

export function shiftProblem(store: Store, s: Shift): string | null {
  if (s.start < 0 || s.end < 0) return "times must be full or half hours, such as 07:30";
  if (s.end <= s.start) return "the shift ends before it starts";
  if (s.start < store.access || s.end > store.lastOut) return `${store.name} lets staff in from ${hhmm(store.access)} to ${hhmm(store.lastOut)}`;
  if (s.end - s.start < 4) return "a shift needs at least two hours";
  if (!hoursOf(store, s.day)) return `${store.name} is closed on ${DAYS[s.day]}`;
  if (!Number.isInteger(s.people) || s.people < 1 || s.people > 40) return "people must be a whole number from 1 to 40";
  return null;
}

/** Replaces the store list. A store that keeps its name keeps its roster, unless the new hours rule a shift out. */
export function readStores(text: string, old: Store[]): Imported<Store[]> {
  const { rows, errors } = table(text, STORES);
  const out: Store[] = [];
  for (const { line, get } of rows) {
    const before = errors.length;
    const fail = (why: string) => void errors.push(`Line ${line}: ${why}`);
    const num = (c: string, min: number, max: number) => {
      const n = get(c) === "" ? NaN : Number(get(c));
      if (!(n >= min && n <= max)) fail(`${c} must be a number from ${min} to ${max}`);
      return n;
    };
    const whole = (c: string, min: number, max: number) => {
      const n = num(c, min, max);
      if (!Number.isNaN(n) && !Number.isInteger(n)) fail(`${c} must be a whole number`);
      return n;
    };
    const time = (c: string) => {
      const n = parseTime(get(c));
      if (n === null) fail(`${c} must be a full or half hour, such as 07:30`);
      return n ?? 0;
    };
    const onDays = (c: string) => {
      const parts = get(c).split(/[\s;|]+/).filter(Boolean);
      const at = parts.map(dayIndex);
      if (at.includes(-1)) fail(`${c} must list days, such as Mon Wed Fri`);
      return DAYS.map((_, i) => at.includes(i));
    };
    const name = get("store");
    if (!name || name.length > 60 || /^[=+\-@]/.test(name)) fail("store needs a name of at most 60 characters that does not start with = + - @");
    if (out.some((s) => s.name.toLowerCase() === name.toLowerCase())) fail(`${clip(name)} is in the file twice`);
    const noSunday = !get("sunday_open") && !get("sunday_close");
    const store: Store = {
      name, format: get("format").replace(/^[=+\-@]+/, "").slice(0, 60), access: time("access"), lastOut: time("last_out"), open: time("open"), close: time("close"),
      sunday: noSunday ? null : { open: time("sunday_open"), close: time("sunday_close") },
      readers: whole("readers", 0, 20), unitsOnHand: num("units_on_hand", 0, 500000), unitsSold: num("units_sold", 0, 20000),
      deliveryUnits: num("delivery_units", 0, 50000), deliveryDays: onDays("delivery_days"), deliveryAt: time("delivery_at"),
      onlineOrders: num("online_orders", 0, 5000), cutoff: time("carrier_cutoff"), visitors: num("visitors", 0, 50000), wage: num("wage", 0, 500),
      minShift: num("min_shift_hours", 2, 9) * 2, drift: num("accuracy_drift", 0, 10), stockroom: num("stockroom_factor", 0.5, 5),
      noticeDays: whole("notice_days", 0, 60), countDays: onDays("count_days"), shifts: [],
    };
    if (errors.length > before) continue;
    if (!Number.isInteger(store.minShift)) fail("min_shift_hours must be a full or half hour");
    const spans = [store, ...(store.sunday ? [store.sunday] : [])];
    if (spans.some((h) => h.close - h.open < 4 || h.open < store.access || h.close >= store.lastOut)) {
      fail("the store must open for at least two hours, after access and before last_out");
    }
    if (errors.length > before) continue;
    store.shifts = (old.find((s) => s.name.toLowerCase() === name.toLowerCase())?.shifts ?? []).filter((s) => !shiftProblem(store, s));
    out.push(store);
  }
  if (out.length > MAX_STORES) errors.push(`${out.length} stores is more than this tool takes (${MAX_STORES}).`);
  return errors.length ? { value: null, errors } : { value: out, errors };
}
