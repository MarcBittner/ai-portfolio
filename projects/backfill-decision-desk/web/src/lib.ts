import type { Entry, Inputs, Manifest } from "./types";

const DAY = 86_400_000;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** Times are wall-clock times of the warehouse, so they are read as UTC and never shifted to the visitor's zone. */
export const at = (iso: string) => Date.parse(iso.length === 10 ? `${iso}T00:00Z` : `${iso.slice(0, 16)}Z`);
export const iso = (ms: number) => new Date(ms).toISOString().slice(0, 16);

export function day(isoDay: string): string {
  const d = new Date(at(isoDay));
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}
export const days = (from: string, to: string) => (from === to ? day(from) : `${day(from)} to ${day(to)}`);
export const clock = (when: string) => when.slice(11, 16);
export const when = (t: string) => `${WEEKDAYS[new Date(at(t)).getUTCDay()]} ${day(t)}, ${clock(t)}`;
export const duration = (minutes: number) => (minutes < 60 ? `${Math.round(minutes)} min` : `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min`);

/** How the run time of a table was worked out, so that the credits can be checked by hand. */
export function runTime(s: { fixed: number; per_day: number; days: number; parts: unknown[] }, size: string, sizeName: string, speedup: number): string {
  const steps = ["XS", "S", "M", "L", "XL"].indexOf(size) - 1;
  const perDay = s.per_day * s.days > 0;
  const n = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  let text = `On Small: ${n(s.fixed)} min to start${perDay ? ` and ${n(s.per_day)} min for each of ${s.days} days` : ""}.`;
  if (perDay && steps > 0) text += ` ${sizeName} does the days ${n(speedup ** steps)} times faster.`;
  if (perDay && steps < 0) text += ` ${sizeName} needs ${n(speedup)} times as long for the days.`;
  if (s.parts.length > 1) text += ` The start is paid again for each of the ${s.parts.length} parts.`;
  return text;
}

const pick = (e: Entry, keys: string[]) => Object.fromEntries(keys.filter((k) => e[k] != null).map((k) => [k, e[k]]));

function config(e: Entry): Entry {
  const c = pick(e.config ?? {}, ["materialized", "incremental_strategy", "unique_key", "event_time", "partition_by"]);
  return { ...c, meta: { ...(e.meta ?? {}), ...(e.config?.meta ?? {}) } };
}

/** Keeps only what the planner reads, so macros, tests and docs never leave the browser. */
export function slim(raw: unknown): Manifest {
  const m = raw as Entry | null;
  if (!m || typeof m !== "object" || typeof m.nodes !== "object" || m.nodes === null || Array.isArray(m.nodes)) {
    throw new Error("This is not a dbt manifest.json: it has no nodes.");
  }
  const map = (group: Entry | undefined, f: (e: Entry) => Entry | null) =>
    Object.fromEntries(Object.entries(group ?? {}).map(([k, v]) => [k, f(v as Entry)]).filter(([, v]) => v)) as Record<string, Entry>;
  const nodes = map(m.nodes, (n) => ["model", "snapshot", "seed"].includes(n?.resource_type)
    ? { ...pick(n, ["unique_id", "name", "resource_type", "relation_name", "compiled_code", "run_seconds"]),
        config: config(n), depends_on: { nodes: n.depends_on?.nodes ?? [] } }
    : null);
  if (!Object.keys(nodes).length) throw new Error("This manifest.json has no models.");
  return {
    metadata: pick(m.metadata ?? {}, ["project_name", "dbt_version", "dbt_schema_version"]),
    nodes,
    sources: map(m.sources, (s) => ({
      ...pick(s, ["unique_id", "name", "source_name", "identifier", "relation_name", "loaded_at_field"]),
      config: config(s), columns: Object.fromEntries(Object.keys(s.columns ?? {}).map((c) => [c, { name: c }])),
    })),
    exposures: map(m.exposures, (e) => ({
      ...pick(e, ["unique_id", "name", "label", "type"]), owner: pick(e.owner ?? {}, ["name"]),
      config: config(e), depends_on: { nodes: e.depends_on?.nodes ?? [] },
    })),
  };
}

export function withRunTimes(m: Manifest, runResults: unknown): { manifest: Manifest; matched: number } {
  const results = (runResults as Entry)?.results;
  if (!Array.isArray(results)) throw new Error("This is not a dbt run_results.json: it has no results.");
  const nodes = { ...m.nodes };
  let matched = 0;
  for (const r of results) {
    if (nodes[r.unique_id] && typeof r.execution_time === "number") {
      nodes[r.unique_id] = { ...nodes[r.unique_id], run_seconds: r.execution_time };
      matched++;
    }
  }
  return { manifest: { ...m, nodes }, matched };
}

export const sourceName = (s: Entry) => `${s.source_name}.${s.name}`;
export const sourceDay = (s: Entry): string => s.config?.meta?.partition_by ?? s.config?.event_time ?? s.loaded_at_field ?? "";

/** Changing the source brings its own columns, date column and retention with it. */
export function pickSource(m: Manifest, name: string, inputs: Inputs): Inputs {
  const s = Object.values(m.sources).find((x) => sourceName(x) === name);
  if (!s) return inputs;
  const date = sourceDay(s);
  const columns = Object.keys(s.columns);
  return { ...inputs, source: name, date_column: date, column: columns.find((c) => c !== date) ?? "", keep_days: s.config?.meta?.keep_days ?? null };
}

export function firstInputs(m: Manifest, base: Inputs, today: string): Inputs {
  const names = Object.values(m.sources).map(sourceName);
  if (names.includes(base.source)) return base;
  if (!names.length) throw new Error("This manifest.json has no sources, so there is nothing a bad load could come from.");
  const back = (n: number) => iso(at(today) - n * DAY).slice(0, 10);
  return pickSource(m, names[0], { ...base, today, bad_from: back(7), bad_to: back(1), start: `${today}T20:00`, history_days: 365 });
}

export function editNode(m: Manifest, id: string, change: { sql?: string; meta?: Entry }): Manifest {
  const n = m.nodes[id];
  const next = { ...n, ...(change.sql === undefined ? {} : { compiled_code: change.sql }),
    config: { ...n.config, meta: { ...(n.config?.meta ?? {}), ...(change.meta ?? {}) } } };
  return { ...m, nodes: { ...m.nodes, [id]: next } };
}

export function setDeadline(m: Manifest, name: string, due: string): Manifest {
  const id = Object.keys(m.exposures).find((k) => m.exposures[k].name === name);
  if (!id) return m;
  const e = m.exposures[id];
  return { ...m, exposures: { ...m.exposures, [id]: { ...e, config: { ...e.config, meta: { ...(e.config?.meta ?? {}), due: due || null } } } } };
}

/** The nightly loads that fall between two moments. */
export function nights(from: number, to: number, nightFrom: string, nightTo: string): [number, number][] {
  const out: [number, number][] = [];
  const minutes = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
  const a = minutes(nightFrom), b = minutes(nightTo) + (minutes(nightTo) <= minutes(nightFrom) ? 1440 : 0);
  for (let d = Math.floor(from / DAY) * DAY - DAY; d <= to; d += DAY) {
    const lo = d + a * 60_000, hi = d + b * 60_000;
    if (hi > from && lo < to) out.push([Math.max(lo, from), Math.min(hi, to)]);
  }
  return out;
}

/** Tick marks at whole hours, at most nine. */
export function ticks(from: number, to: number): number[] {
  const step = [1, 2, 3, 4, 6, 12, 24, 48, 96].find((h) => (to - from) / (h * 3_600_000) <= 9) ?? 168;
  const out = [];
  for (let t = Math.ceil(from / (step * 3_600_000)) * step * 3_600_000; t <= to; t += step * 3_600_000) out.push(t);
  return out;
}
