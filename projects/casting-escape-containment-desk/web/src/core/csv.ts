import { MAX_ORDERS } from "./plan";
import { STEPS, type Dataset, type Step } from "./types";

export const TABLES = ["blades", "inspections", "checks", "capability", "causes", "orders"] as const;
export type Table = (typeof TABLES)[number];
export type Texts = Record<Table, string>;

export const COLUMNS: Record<Table, string[]> = {
  blades: ["serial", "part", "heat", "shell", "furnace", "run", "hip", "heat_treat", "location", "customer", "reported_defect"],
  inspections: ["serial", "station", "at", "after_step", "result"],
  checks: ["station", "at", "result"],
  capability: ["station", "defect", "hits", "trials"],
  causes: ["defect", "step"],
  orders: ["order", "customer", "part", "qty", "late_cost", "released"],
};
const MAX_ROWS: Record<Table, number> = { blades: 2000, inspections: 10000, checks: 2000, capability: 200, causes: 100, orders: 100 };
const MAX_ERRORS = 12;
const MAX_CELL = 60;

const cell = (v: string | number) => (/[",\n\r]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
const yes = (b: boolean) => (b ? "yes" : "no");

export function toCsv(ds: Dataset): Texts {
  const rows: Record<Table, (string | number)[][]> = {
    blades: ds.blades.map((b) => [b.serial, b.part, b.heat, b.shell, b.furnace, b.run, b.hip, b.heat_treat, b.location, b.customer, yes(b.reported)]),
    inspections: ds.inspections.map((i) => [i.serial, i.station, i.at, i.after, i.result]),
    checks: ds.checks.map((c) => [c.station, c.at, c.result]),
    capability: ds.capability.map((c) => [c.station, c.mode, c.hits, c.trials]),
    causes: ds.causes.map((c) => [c.mode, c.step]),
    orders: ds.orders.map((o) => [o.id, o.customer, o.part, o.qty, o.late_cost, yes(o.released)]),
  };
  return Object.fromEntries(
    TABLES.map((t) => [t, [COLUMNS[t], ...rows[t]].map((r) => r.map(cell).join(",")).join("\n")]),
  ) as Texts;
}

function splitCsv(text: string): { line: number; cells: string[] }[] {
  const out: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let cur = "";
  let quoted = false;
  let line = 1;
  let start = 1;
  const src = `${text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n")}\n`;
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (ch === "\n") line++;
    if (quoted) {
      if (ch !== '"') cur += ch;
      else if (src[i + 1] === '"') {
        cur += '"';
        i++;
      } else quoted = false;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") {
      cells.push(cur.trim());
      cur = "";
    } else if (ch === "\n") {
      cells.push(cur.trim());
      if (cells.some((c) => c !== "")) out.push({ line: start, cells });
      cells = [];
      cur = "";
      start = line;
    } else cur += ch;
  }
  if (quoted) out.push({ line: start, cells: [] });
  return out;
}

function realTime(v: string): boolean {
  if (!/^\d{4}-\d\d-\d\d \d\d:\d\d$/.test(v)) return false;
  const t = new Date(`${v.replace(" ", "T")}:00Z`);
  return !Number.isNaN(t.getTime()) && t.toISOString().slice(0, 16).replace("T", " ") === v;
}

/** `limits` is off for work saved by the desk itself, which grows by each result a person records. */
export function fromCsv(texts: Texts, limits = true): { data: Dataset | null; errors: string[] } {
  const errors: string[] = [];

  function read<T>(table: Table, make: (get: Getter) => T): T[] {
    const [head, ...body] = splitCsv(texts[table]);
    const at = COLUMNS[table].map((c) => head?.cells.indexOf(c) ?? -1);
    if (at.includes(-1)) {
      errors.push(`${table}: the first line must name the columns ${COLUMNS[table].join(", ")}.`);
      return [];
    }
    if (limits && body.length > MAX_ROWS[table]) {
      errors.push(`${table}: at most ${MAX_ROWS[table]} rows, this has ${body.length}.`);
      return [];
    }
    return body.map(({ line, cells }) => {
      const bad = (m: string) => void errors.push(`${table}, line ${line}: ${m}.`);
      if (cells.length !== head.cells.length) bad(`${head.cells.length} values expected, ${cells.length} found`);
      cells.forEach((v, i) => {
        if (v.length > MAX_CELL) bad(`${head.cells[i] || "a value"} is longer than ${MAX_CELL} characters`);
      });
      const raw = (c: string) => cells[head.cells.indexOf(c)] ?? "";
      return make({
        bad,
        any: raw,
        text: (c) => raw(c) || (bad(`${c} is empty`), ""),
        whole: (c, min) => {
          const v = raw(c);
          if (!/^\d{1,9}$/.test(v) || Number(v) < min) bad(`${c} must be a whole number of ${min} or more`);
          return Number(v);
        },
        time: (c) => {
          if (!realTime(raw(c))) bad(`${c} must be a real time like 2026-12-18 07:00`);
          return raw(c);
        },
        one: (c, of) => {
          const v = raw(c) as (typeof of)[number];
          if (!of.includes(v)) bad(`${c} must be one of ${of.join(", ")}`);
          return v;
        },
      });
    });
  }

  const serials = new Set<string>();
  const blades = read("blades", (g) => {
    const serial = g.text("serial");
    if (serials.has(serial)) g.bad(`serial ${serial} is there twice`);
    serials.add(serial);
    const location = g.one("location", ["in_house", "shipped"] as const);
    return {
      serial, part: g.text("part"), heat: g.text("heat"), shell: g.text("shell"), furnace: g.text("furnace"),
      run: g.whole("run", 0), hip: g.text("hip"), heat_treat: g.text("heat_treat"), location,
      customer: location === "shipped" ? g.text("customer") : g.any("customer"),
      reported: g.one("reported_defect", ["yes", "no"] as const) === "yes",
    };
  });
  const bladesRead = serials.size > 0;
  const inspections = read("inspections", (g) => {
    const serial = g.text("serial");
    if (bladesRead && serial && !serials.has(serial)) g.bad(`there is no blade ${serial}`);
    return {
      serial, station: g.text("station"), at: g.time("at"), after: g.one<Step>("after_step", STEPS),
      result: g.one("result", ["accept", "reject"] as const),
    };
  });
  const checks = read("checks", (g) => ({
    station: g.text("station"), at: g.time("at"), result: g.one("result", ["pass", "fail"] as const),
  }));
  const pairs = new Set<string>();
  const capability = read("capability", (g) => {
    const row = { station: g.text("station"), mode: g.text("defect"), hits: g.whole("hits", 0), trials: g.whole("trials", 1) };
    if (row.hits > row.trials) g.bad("hits cannot be more than trials");
    if (row.trials > 10000) g.bad("trials must be 10000 or fewer");
    const key = JSON.stringify([row.station, row.mode]);
    if (pairs.has(key)) g.bad(`${row.station} has two rows for ${row.mode}`);
    pairs.add(key);
    return row;
  });
  const causes = read("causes", (g) => ({ mode: g.text("defect"), step: g.one<Step>("step", STEPS) }));
  const ids = new Set<string>();
  const orders = read("orders", (g) => {
    const id = g.text("order");
    if (ids.has(id)) g.bad(`order ${id} is there twice`);
    ids.add(id);
    return {
      id, customer: g.text("customer"), part: g.text("part"), qty: g.whole("qty", 1), late_cost: g.whole("late_cost", 0),
      released: g.one("released", ["yes", "no"] as const) === "yes",
    };
  });

  if (errors.length === 0) {
    if (!blades.some((b) => b.reported) && !inspections.some((i) => i.result === "reject")) {
      errors.push("blades: mark at least one blade with reported_defect = yes, or record a reject.");
    }
    if (causes.length === 0) errors.push("causes: name at least one step that can cause the defect.");
    if (orders.filter((o) => !o.released).length > MAX_ORDERS) errors.push(`orders: at most ${MAX_ORDERS} open orders.`);
  }
  if (errors.length > 0) {
    const more = errors.length - MAX_ERRORS;
    return { data: null, errors: more > 0 ? [...errors.slice(0, MAX_ERRORS), `and ${more} more.`] : errors };
  }
  return { data: { blades, inspections, checks, capability, causes, orders }, errors: [] };
}

interface Getter {
  bad: (message: string) => void;
  any: (column: string) => string;
  text: (column: string) => string;
  whole: (column: string, min: number) => number;
  time: (column: string) => string;
  one: <V extends string>(column: string, of: readonly V[]) => V;
}
