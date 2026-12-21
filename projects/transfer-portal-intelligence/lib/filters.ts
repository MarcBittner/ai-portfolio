import { ALL_POSITIONS, CLASSES, CONFERENCES, SCHOOLS, SPORTS, STATES, STATUSES } from "./domain";

export interface Filters {
  sport?: string;
  position?: string[];
  cls?: string[];
  elig_min?: number;
  conf?: string;
  state?: string[];
  status?: string[];
  height_min?: number;
  height_max?: number;
  stat_min?: number;
  agent?: "yes" | "no";
  q?: string;
  school?: string;
  prod?: string[];
}
export const FILTER_KEYS = ["sport", "position", "cls", "elig_min", "conf", "state", "status", "height_min", "height_max", "stat_min", "agent", "q", "school", "prod"] as const;
export const PRODS = ["Elite", "High", "Solid", "Developing"];

const asList = (v: unknown): string[] =>
  (Array.isArray(v) ? v : typeof v === "string" ? v.split(",") : v == null ? [] : [String(v)]).map((x) => String(x).trim()).filter(Boolean);
const asInt = (v: unknown): number | null => {
  if (v === "" || v == null) return null;
  const n = Number(v);
  return Number.isInteger(n) ? n : null;
};

export interface Validated {
  filters: Filters;
  rejected: string[];
}

export function validateFilters(raw: Record<string, unknown>): Validated {
  const f: Filters = {};
  const rejected: string[] = [];
  const show = (x: unknown) => String(x).replace(/[^\w .'\-,;:=<>]/g, "?").slice(0, 30);
  const listOf = (key: string, allowed: readonly string[], map?: (s: string) => string | undefined) => {
    const out: string[] = [];
    for (const item of asList(raw[key])) {
      const hit = map ? map(item) : allowed.find((a) => a.toLowerCase() === item.toLowerCase());
      if (hit && allowed.includes(hit)) out.push(hit);
      else rejected.push(`${key}: "${show(item)}" is not an allowed value`);
    }
    return out.length ? Array.from(new Set(out)) : undefined;
  };
  for (const [key, val] of Object.entries(raw)) {
    if (val === "" || val == null || (Array.isArray(val) && !val.length)) continue;
    switch (key) {
      case "sport": {
        const hit = SPORTS.find((s) => s.toLowerCase() === String(val).toLowerCase());
        if (hit) f.sport = hit;
        else rejected.push(`sport: "${show(val)}" is not an allowed value`);
        break;
      }
      case "position": f.position = listOf(key, ALL_POSITIONS, (s) => s.toUpperCase()); break;
      case "cls": f.cls = listOf(key, CLASSES, (s) => s.toUpperCase()); break;
      case "status": f.status = listOf(key, STATUSES, (s) => ({ uncommitted: "portal", available: "portal", "in portal": "portal", "in the portal": "portal", unsigned: "portal", "on roster": "rostered" } as Record<string, string>)[s.toLowerCase()] ?? s.toLowerCase()); break;
      case "prod": f.prod = listOf(key, PRODS, (s) => PRODS.find((p) => p.toLowerCase() === s.toLowerCase())); break;
      case "state": {
        const codes = Object.keys(STATES);
        f.state = listOf(key, codes, (s) => (codes.includes(s.toUpperCase()) ? s.toUpperCase() : codes.find((c) => STATES[c].toLowerCase() === s.toLowerCase())));
        break;
      }
      case "conf": {
        const hit = CONFERENCES.find((c) => c.id === String(val) || c.name.toLowerCase() === String(val).toLowerCase());
        if (hit) f.conf = hit.id;
        else rejected.push(`conf: "${show(val)}" is not an allowed value`);
        break;
      }
      case "school": {
        const hit = SCHOOLS.find((s) => s.id === String(val) || s.name.toLowerCase() === String(val).toLowerCase());
        if (hit) f.school = hit.id;
        else rejected.push(`school: "${show(val)}" is not an allowed value`);
        break;
      }
      case "elig_min": case "height_min": case "height_max": case "stat_min": {
        const n = asInt(val);
        const [lo, hi] = key === "elig_min" ? [0, 4] : key === "stat_min" ? [0, 10000] : [60, 90];
        if (n !== null && n >= lo && n <= hi) f[key] = n;
        else rejected.push(`${key}: "${show(val)}" must be a whole number from ${lo} to ${hi}`);
        break;
      }
      case "agent":
        if (val === "yes" || val === "no") f.agent = val;
        else rejected.push(`agent: "${show(val)}" must be yes or no`);
        break;
      case "q": {
        const s = String(val).trim();
        if (/^[A-Za-z][A-Za-z .'\-]{0,39}$/.test(s)) f.q = s;
        else rejected.push(`q: name search accepts letters, spaces, apostrophes and hyphens only`);
        break;
      }
      default:
        rejected.push(`unknown field "${show(key)}"`);
    }
  }
  for (const k of Object.keys(f) as (keyof Filters)[]) if (f[k] === undefined) delete f[k];
  return { filters: f, rejected };
}

export function buildWhere(f: Filters, start = 3): { sql: string; params: unknown[] } {
  const w: string[] = [];
  const params: unknown[] = [];
  const p = (v: unknown) => {
    params.push(v);
    return `$${start + params.length - 1}`;
  };
  if (f.sport) w.push(`p.sport = ${p(f.sport)}`);
  if (f.position?.length) w.push(`p.position = ANY(${p(f.position)}::text[])`);
  if (f.cls?.length) w.push(`p.cls = ANY(${p(f.cls)}::text[])`);
  if (f.elig_min !== undefined) w.push(`p.elig_left >= ${p(f.elig_min)}::int`);
  if (f.conf) w.push(`p.conf_id = ${p(f.conf)}`);
  if (f.state?.length) w.push(`p.home_state = ANY(${p(f.state)}::text[])`);
  if (f.status?.length) w.push(`p.status = ANY(${p(f.status)}::text[])`);
  if (f.height_min !== undefined) w.push(`p.height >= ${p(f.height_min)}::int`);
  if (f.height_max !== undefined) w.push(`p.height <= ${p(f.height_max)}::int`);
  if (f.stat_min !== undefined) w.push(`p.stat_value >= ${p(f.stat_min)}::int`);
  if (f.agent === "yes") w.push(`p.agent IS NOT NULL`);
  if (f.agent === "no") w.push(`p.agent IS NULL`);
  if (f.q) w.push(`(p.first || ' ' || p.last) ILIKE ${p("%" + f.q.replace(/[%_\\]/g, "") + "%")}`);
  if (f.school) w.push(`(p.cur_school_id = ${p(f.school)} OR p.school_id = $${start + params.length - 1})`);
  if (f.prod?.length) w.push(`p.prod = ANY(${p(f.prod)}::text[])`);
  return { sql: w.length ? w.join(" AND ") : "true", params };
}

export function filtersToQuery(f: Filters): string {
  const u = new URLSearchParams();
  for (const k of FILTER_KEYS) {
    const v = f[k];
    if (v === undefined) continue;
    u.set(k, Array.isArray(v) ? v.join(",") : String(v));
  }
  return u.toString();
}

export function describeFilters(f: Filters): string[] {
  const conf = (id: string) => CONFERENCES.find((c) => c.id === id)?.name ?? id;
  const out: string[] = [];
  if (f.sport) out.push(f.sport);
  if (f.position) out.push(`position ${f.position.join("/")}`);
  if (f.cls) out.push(`class ${f.cls.join("/")}`);
  if (f.elig_min !== undefined) out.push(`${f.elig_min}+ years eligibility left`);
  if (f.conf) out.push(conf(f.conf));
  if (f.school) out.push(SCHOOLS.find((s) => s.id === f.school)?.name ?? f.school);
  if (f.state) out.push(`home state ${f.state.join("/")}`);
  if (f.status) out.push(`status ${f.status.join("/")}`);
  if (f.height_min !== undefined) out.push(`height at least ${Math.floor(f.height_min / 12)}'${f.height_min % 12}"`);
  if (f.height_max !== undefined) out.push(`height at most ${Math.floor(f.height_max / 12)}'${f.height_max % 12}"`);
  if (f.stat_min !== undefined) out.push(`key stat at least ${f.stat_min}`);
  if (f.agent) out.push(f.agent === "yes" ? "has an agent" : "no agent");
  if (f.prod) out.push(`production ${f.prod.join("/")}`);
  if (f.q) out.push(`name contains "${f.q}"`);
  return out;
}
