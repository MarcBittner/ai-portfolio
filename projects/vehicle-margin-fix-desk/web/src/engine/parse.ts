import { SPLIT_KWH_PER_KG, type Basis, type CellRun, type Fix, type MassItem, type Rules, type Run, type Test, type Vehicle } from "./model";

export type Tables = { runs: string; cells: string; masses: string; fixes: string; tests: string };
export type TableKey = keyof Tables;
export const TABLE_NAMES: Record<TableKey, string> = {
  runs: "Hot-fire runs", cells: "Electrolyser runs", masses: "Mass list", fixes: "Fixes asked for", tests: "Tests you could run",
};
export const MAX_FIXES = 7;
export const MAX_TESTS = 6;
const MAX_ROWS = 60;
const MAX_TEXT = 80;

type Kind = { text: true; optional?: boolean } | { min: number; max: number } | { of: string[] };
type Columns = Record<string, Kind>;
const num = (min: number, max: number): Kind => ({ min, max });
const text: Kind = { text: true };
const COLUMNS: Record<TableKey, Columns> = {
  runs: { run: text, thrust_n: num(0.001, 1e6), flow_g_s: num(0.0001, 1e6), counted: { of: ["yes", "no"] }, note: { text: true, optional: true } },
  cells: { run: text, watts: num(1, 1e6), water_g_h: num(0.1, 1e6), counted: { of: ["yes", "no"] }, note: { text: true, optional: true } },
  masses: { item: text, kg: num(0.001, 1e6), basis: { of: ["weighed", "drawn", "guess"] } },
  fixes: {
    fix: text, lead: text, team: text, build_days: num(0, 400), stand_days: num(0, 400), mass_kg: num(-1e5, 1e5), isp_s: num(-500, 500),
    kwh_per_kg: num(-20, 20), leak_g_day: num(-1e5, 1e5), power_w: num(-1e6, 1e6), radiator_w: num(-1e6, 1e6), water_kg: num(-1e5, 1e5),
  },
  tests: { test: text, measures: { of: ["isp", "kwh", "mass"] }, more_runs: num(0, 1000), new_meter_pct: num(0, 50), days: num(0, 400) },
};
export const HEADERS = Object.fromEntries(Object.entries(COLUMNS).map(([k, c]) => [k, Object.keys(c).join(",")])) as Tables;

export function cells(line: string): string[] {
  const sep = line.includes("\t") ? "\t" : ",";
  const out: string[] = [];
  let cur = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"' && quoted && line[i + 1] === '"') { cur += '"'; i++; }
    else if (c === '"') quoted = !quoted;
    else if (c === sep && !quoted) { out.push(cur.trim()); cur = ""; }
    else cur += c;
  }
  return [...out, cur.trim()];
}

const put = (xs: string[], sep: string) => xs.map((x) => (x.includes(sep) || x.includes('"') ? `"${x.replace(/"/g, '""')}"` : x)).join(sep);
const heading = (csv: string) => {
  const line = csv.replace(/^\uFEFF/, "").split(/\r?\n/).find((l) => l.trim()) ?? "";
  return { cols: cells(line.toLowerCase()), sep: line.includes("\t") ? "\t" : "," };
};

/** Adds a run to a table whose columns may stand in any order. */
export function withRun(csv: string, run: Record<string, string>): string {
  const { cols, sep } = heading(csv);
  return `${csv.trimEnd()}\n${put(cols.map((c) => run[c] ?? ""), sep)}\n`;
}

export function countRun(csv: string, run: string): string {
  const { cols } = heading(csv);
  return csv.split(/\r?\n/).map((l) => {
    const got = cells(l);
    if ((got[cols.indexOf("run")] ?? "").slice(0, MAX_TEXT) !== run) return l;
    got[cols.indexOf("counted")] = "yes";
    return put(got, l.includes("\t") ? "\t" : ",");
  }).join("\n");
}

type Row = Record<string, string | number>;

export function table(key: TableKey, csv: string): { rows: Row[]; errors: string[] } {
  const cols = COLUMNS[key];
  const errors: string[] = [], rows: Row[] = [];
  const lines = csv.replace(/^\uFEFF/, "").split(/\r?\n/).map((l, i) => ({ l, n: i + 1 })).filter((x) => x.l.trim());
  if (!lines.length) return { rows, errors: ["The table is empty."] };
  const head = cells(lines[0].l.toLowerCase());
  const missing = Object.entries(cols).filter(([c, k]) => !head.includes(c) && !("optional" in k)).map(([c]) => c);
  if (missing.length) return { rows, errors: [`The first line must name the columns. Missing: ${missing.join(", ")}.`] };
  if (lines.length - 1 > MAX_ROWS) return { rows, errors: [`${lines.length - 1} rows. The limit is ${MAX_ROWS}.`] };
  const seen = new Set<string>();
  for (const { l, n } of lines.slice(1)) {
    const got = cells(l);
    const row: Row = {};
    for (const [c, k] of Object.entries(cols)) {
      const raw = got[head.indexOf(c)] ?? "";
      if ("of" in k) {
        const low = raw.toLowerCase();
        if (k.of.includes(low)) row[c] = low;
        else errors.push(`Line ${n}: ${c} is "${raw.slice(0, 30)}". Use ${k.of.join(", ")}.`);
      } else if ("min" in k) {
        const x = Number(raw);
        if (raw === "" || !Number.isFinite(x)) errors.push(`Line ${n}: ${c} is "${raw.slice(0, 30)}", not a number.`);
        else if (x < k.min || x > k.max) errors.push(`Line ${n}: ${c} is ${x}. It must lie between ${k.min} and ${k.max}.`);
        else row[c] = x;
      } else if (!raw && !k.optional) errors.push(`Line ${n}: ${c} is empty.`);
      else row[c] = raw.slice(0, MAX_TEXT);
    }
    const name = String(row[Object.keys(cols)[0]] ?? "").toLowerCase();
    if (name && seen.has(name)) errors.push(`Line ${n}: "${name}" is in the table twice.`);
    seen.add(name);
    rows.push(row);
  }
  if (lines.length === 1 && key !== "fixes" && key !== "tests") errors.push("There is a heading and no rows.");
  return { rows, errors };
}

const n = (r: Row, c: string) => r[c] as number;
const s = (r: Row, c: string) => (r[c] ?? "") as string;

export type Errors = Partial<Record<TableKey, string[]>>;

export function build(t: Tables, rules: Rules): { vehicle?: Vehicle; errors: Errors } {
  const errors: Errors = {};
  const read = (k: TableKey) => {
    const r = table(k, t[k]);
    if (r.errors.length) errors[k] = r.errors;
    return r.rows;
  };
  const fail = (k: TableKey, m: string) => { errors[k] ??= [m]; };
  const vehicle: Vehicle = {
    runs: read("runs").map((r): Run => ({ run: s(r, "run"), thrust: n(r, "thrust_n"), flow: n(r, "flow_g_s"), counted: r.counted === "yes", note: s(r, "note") })),
    cells: read("cells").map((r): CellRun => ({ run: s(r, "run"), watts: n(r, "watts"), water: n(r, "water_g_h"), counted: r.counted === "yes", note: s(r, "note") })),
    masses: read("masses").map((r): MassItem => ({ item: s(r, "item"), kg: n(r, "kg"), basis: r.basis as Basis })),
    fixes: read("fixes").map((r): Fix => ({
      fix: s(r, "fix"), lead: s(r, "lead"), team: s(r, "team"), build: n(r, "build_days"), stand: n(r, "stand_days"), mass: n(r, "mass_kg"),
      isp: n(r, "isp_s"), kwh: n(r, "kwh_per_kg"), leak: n(r, "leak_g_day"), power: n(r, "power_w"), radiator: n(r, "radiator_w"), water: n(r, "water_kg"),
    })),
    tests: read("tests").map((r): Test => ({ test: s(r, "test"), measures: r.measures === "mass" ? "dry" : (r.measures as "isp" | "kwh"), runs: n(r, "more_runs"), cal: n(r, "new_meter_pct"), days: n(r, "days") })),
    rules,
  };
  for (const k of ["runs", "cells"] as const) {
    if (vehicle[k].filter((r) => r.counted).length < 3) fail(k, "At least 3 counted runs are needed to know the scatter.");
  }
  if (vehicle.fixes.length > MAX_FIXES) fail("fixes", `${vehicle.fixes.length} fixes. The limit is ${MAX_FIXES}, because each combination and each order is tried.`);
  if (vehicle.tests.length > MAX_TESTS) fail("tests", `${vehicle.tests.length} tests. The limit is ${MAX_TESTS}.`);
  if (!Object.keys(errors).length) {
    const worst = (f: (x: Fix) => number) => vehicle.fixes.reduce((a, x) => a + Math.min(0, f(x)), 0) * (1 + rules.delivery / 100);
    const kwh = vehicle.cells.filter((r) => r.counted).map((r) => r.watts / r.water);
    const lowest = kwh.reduce((a, b) => a + b, 0) / kwh.length;
    if (lowest < SPLIT_KWH_PER_KG) fail("cells", `The runs average ${lowest.toFixed(2)} kWh per kg. Splitting water takes at least ${SPLIT_KWH_PER_KG.toFixed(2)}.`);
    else if (lowest + worst((f) => f.kwh) < SPLIT_KWH_PER_KG) fail("fixes", `Together the fixes bring the electrolyser below ${SPLIT_KWH_PER_KG.toFixed(2)} kWh per kg, the least that splitting water takes.`);
    if (rules.power + worst((f) => f.power) <= 0) fail("fixes", "Together the fixes leave no power for the electrolyser.");
    if (rules.radiator + worst((f) => f.radiator) <= 0) fail("fixes", "Together the fixes leave no radiator.");
    if (rules.water + worst((f) => f.water) <= rules.residual) fail("fixes", "Together the fixes leave no water to burn.");
    const dry = vehicle.masses.reduce((a, x) => a + x.kg, 0);
    if (dry + worst((f) => f.mass) <= 0) fail("fixes", "Together the fixes weigh more off than the vehicle has.");
  }
  return Object.keys(errors).length ? { errors } : { vehicle, errors };
}
