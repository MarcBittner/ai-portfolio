import { day, toIso } from "./dates";
import { fits } from "./engine";
import { KINDS, KIND_NAME } from "./types";
import type { Crew, Kind, Kit, Program, Venue } from "./types";

export const MAX_ROOMS = 9;
const MAX_ROWS = 60;
const MAX_NAME = 40;

export const COLUMNS = {
  rooms: ["name", "opens_for", "due", "kit_types", "power", "seats", "screen_m", "room_ready", "impact_issued", "single_line_issued",
    "network_issued", "manuals_issued", "miss_cost", "day_cost", "crew", "visit", "pilot", "nights"],
  kits: ["id", "type", "power", "size", "room", "state", "date", "air", "added_days"],
  crews: ["id", "free", "fee"],
} as const;
export type Table = keyof typeof COLUMNS;

const cell = (x: string | number) => (/[",\n\t]/.test(String(x)) ? `"${String(x).replace(/"/g, '""')}"` : String(x));

export function toCsv(p: Program, t: Table): string {
  const rows: (string | number)[][] = t === "rooms"
    ? p.venues.map((v) => [v.name, v.film, toIso(v.target), v.needs.join("+"), v.power, v.seats, v.screen, toIso(v.room), toIso(v.impact),
      toIso(v.singleLine), toIso(v.network), toIso(v.manuals), v.missLoss, v.dayLoss, v.crew, v.visit, v.pilot ? "yes" : "no", v.shift ? "yes" : "no"])
    : t === "kits"
      ? p.kits.map((k) => [k.id, k.kind, k.power, k.size, k.venue, k.state, toIso(k.date), k.air ? "yes" : "no", k.added])
      : p.crews.map((c) => [c.id, toIso(c.free), c.fee]);
  return [[...COLUMNS[t]], ...rows].map((r) => r.map(cell).join(",")).join("\n");
}

function split(text: string): string[][] {
  const sep = text.split("\n", 1)[0].includes("\t") ? "\t" : ",";
  const rows: string[][] = [];
  let row: string[] = [];
  let cur = "";
  let quoted = false;
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n") + "\n";
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cur += c; i++; } else if (c === '"') quoted = false;
      else cur += c;
    } else if (c === '"' && cur === "") quoted = true;
    else if (c === sep || c === "\n") {
      row.push(cur.trim());
      cur = "";
      if (c === "\n") { rows.push(row); row = []; }
    } else cur += c;
  }
  return rows;
}

/** Reads the three tables. Returns either a program or every fault found, each with its table and line. */
export function fromCsv(p: Program, text: Record<Table, string>): { program?: Program; faults: string[] } {
  const faults: string[] = [];
  const read = <T,>(t: Table, make: (get: Getter) => T): T[] => {
    const lines = split(text[t]).map((cells, i) => ({ cells, line: i + 1 })).filter((x) => x.cells.some(Boolean));
    if (!lines.length) { faults.push(`${t}: the table is empty`); return []; }
    const head = lines[0].cells.map((h) => h.toLowerCase());
    const missing = COLUMNS[t].filter((c) => !head.includes(c));
    if (missing.length) { faults.push(`${t}: the first line must name the columns. Missing: ${missing.join(", ")}`); return []; }
    if (lines.length === 1) faults.push(`${t}: there is no row below the column names`);
    if (lines.length > MAX_ROWS + 1) { faults.push(`${t}: at most ${MAX_ROWS} rows`); return []; }
    return lines.slice(1).map(({ cells, line }) => make(getter(cells, head, `${t} line ${line}`, faults)));
  };
  const venues = read<Venue>("rooms", (g) => ({
    id: g.text("name"), name: g.text("name"), film: g.text("opens_for"), target: g.date("due"), needs: g.kinds("kit_types"), power: g.text("power"),
    seats: g.whole("seats"), screen: g.whole("screen_m"), room: g.date("room_ready"), impact: g.date("impact_issued"),
    singleLine: g.date("single_line_issued"), network: g.date("network_issued"), manuals: g.date("manuals_issued"),
    missLoss: g.whole("miss_cost"), dayLoss: g.whole("day_cost"), crew: g.text("crew"), visit: g.whole("visit"),
    pilot: g.yes("pilot"), shift: g.yes("nights"), hold: false,
  }));
  const kits = read<Kit>("kits", (g) => ({
    id: g.text("id"), kind: g.one("type", KINDS), power: g.text("power"), size: g.whole("size"), venue: g.text("room", true),
    state: g.one("state", ["factory", "moving", "stock"] as const), date: g.date("date"), air: g.yes("air"), added: g.whole("added_days"),
  }));
  const crews = read<Crew>("crews", (g) => ({ id: g.text("id"), free: g.date("free"), fee: g.whole("fee") }));
  if (faults.length) return { faults };
  const program = { ...p, venues, kits, crews, committed: 0 };
  faults.push(...faultsOf(program));
  return faults.length ? { faults } : { program, faults };
}

/** What would stop the planner from giving a meaningful answer. */
export function faultsOf(p: Program): string[] {
  const out: string[] = [];
  const twice = (what: string, ids: string[]) => {
    for (const id of new Set(ids.filter((x, i) => ids.indexOf(x) !== i))) out.push(`${what} "${id}" is listed twice`);
  };
  twice("Room", p.venues.map((v) => v.id));
  twice("Kit", p.kits.map((k) => k.id));
  twice("Crew", p.crews.map((c) => c.id));
  if (p.venues.length > MAX_ROOMS) out.push(`At most ${MAX_ROOMS} rooms in one plan`);
  if (p.crews.length > 6) out.push("At most 6 crews in one plan");
  for (const k of p.kits) if (k.venue && !p.venues.some((v) => v.id === k.venue)) out.push(`Kit ${k.id}: there is no room "${k.venue}"`);
  for (const v of p.venues) {
    if (!p.crews.some((c) => c.id === v.crew)) out.push(`Room ${v.name}: there is no crew "${v.crew}"`);
    for (const kind of v.needs) {
      const own = p.kits.filter((k) => k.kind === kind && k.venue === v.id);
      if (own.length !== 1) out.push(`Room ${v.name} needs one ${KIND_NAME[kind].toLowerCase()} and has ${own.length}`);
      else if (!fits(own[0], v)) out.push(`Room ${v.name}: ${own[0].id} does not fit (power or size)`);
    }
    if (p.venues.some((w) => w !== v && w.crew === v.crew && w.visit === v.visit && w.id < v.id)) out.push(`${v.crew} has two rooms with visit ${v.visit}`);
  }
  return out;
}

interface Getter {
  text(c: string, blank?: boolean): string;
  date(c: string): number;
  whole(c: string): number;
  yes(c: string): boolean;
  one<T extends string>(c: string, of: readonly T[]): T;
  kinds(c: string): Kind[];
}

function getter(cells: string[], head: string[], where: string, faults: string[]): Getter {
  const raw = (c: string) => cells[head.indexOf(c)] ?? "";
  const bad = (c: string, why: string) => { faults.push(`${where}, ${c}: ${why}`); };
  return {
    text(c, blank = false) {
      if (!raw(c) && !blank) bad(c, "is empty");
      if (raw(c).length > MAX_NAME) bad(c, `is longer than ${MAX_NAME} characters`);
      return raw(c);
    },
    date(c) {
      const d = day(raw(c));
      if (Number.isNaN(d)) bad(c, `"${raw(c).slice(0, 20)}" is not a date like 2027-02-12`);
      else if (d < day("2020-01-01") || d > day("2040-12-31")) bad(c, "must lie between 2020 and 2040");
      return d;
    },
    whole(c) {
      const t = raw(c).replace(/[$ ,]/g, "") || "0";
      if (!/^\d{1,9}$/.test(t)) { bad(c, `"${raw(c).slice(0, 20)}" is not a whole number of 0 or more`); return 0; }
      return +t;
    },
    yes: (c) => /^(yes|y|true|1)$/i.test(raw(c)),
    one(c, of) {
      const t = raw(c).toLowerCase() as (typeof of)[number];
      if (!of.includes(t)) bad(c, `"${raw(c).slice(0, 20)}" is not one of ${of.join(", ")}`);
      return t;
    },
    kinds(c) {
      const list = raw(c).toLowerCase().split(/[+;\s]+/).filter(Boolean) as Kind[];
      const odd = list.filter((k) => !KINDS.includes(k));
      if (!list.length || odd.length) bad(c, `use ${KINDS.join("+")}, separated by +`);
      return KINDS.filter((k) => list.includes(k));
    },
  };
}
