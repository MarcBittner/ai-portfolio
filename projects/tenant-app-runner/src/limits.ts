export interface Limits {
  memoryMb: number;
  timeoutMs: number;
  concurrency: number;
  rps: number;
}

export type Risk = "forbidden" | "memory" | "cpu" | "traffic" | "none";

export const FLOOR: Limits = { memoryMb: 32, timeoutMs: 50, concurrency: 1, rps: 5 };
export const CEILING: Limits = { memoryMb: 128, timeoutMs: 1000, concurrency: 8, rps: 100 };
export const KEYS = Object.keys(CEILING) as (keyof Limits)[];

export interface Finding {
  risk: Risk;
  line: number;
  text: string;
}

const FORBIDDEN: [RegExp, string][] = [
  [/\bimport\b|\brequire\s*\(/, "loads a module; tenant code gets no modules"],
  [/\bprocess\b/, "touches the host process and its environment"],
  [/\beval\s*\(|\bFunction\s*\(/, "builds code at run time"],
  [/\bfetch\s*\(/, "opens outbound network connections"],
];

/** Deploy-time source check. A screen for obvious problems, not a security boundary. */
export function inspect(code: string): Finding[] {
  const lines = code.split("\n");
  const found: Finding[] = [];
  const add = (risk: Risk, i: number, text: string) => found.push({ risk, line: i + 1, text });
  lines.forEach((l, i) => {
    for (const [re, why] of FORBIDDEN) if (re.test(l)) add("forbidden", i, why);
    const store = /^(?:const|let|var)\s+(\w+)\s*=\s*(?:\[\]|new Map\(\)|new Set\(\))/.exec(l);
    if (store && new RegExp(`\\b${store[1]}\\.(push|set|add)\\(`).test(code))
      add("memory", i, `"${store[1]}" lives as long as the app and only grows`);
    if (/\([^()]*[+*][^()]*\)[+*]/.test(l.match(/\/(?:\\.|[^/\n])+\//)?.[0] ?? ""))
      add("cpu", i, "regular expression with nested repeats can backtrack for seconds");
    if (/while\s*\(\s*(true|1)\s*\)|for\s*\(\s*;\s*;\s*\)/.test(l)) add("cpu", i, "loop with no exit condition");
    const loop = /for\s*\(.*<=?\s*([\d_]+)\s*;/.exec(l);
    if (loop && Number(loop[1].replaceAll("_", "")) >= 1_000_000)
      add("traffic", i, "heavy fixed work on every request; a burst will eat the CPU");
  });
  return found;
}

export function mainRisk(findings: Finding[]): Risk {
  for (const r of ["forbidden", "memory", "cpu", "traffic"] as const)
    if (findings.some((f) => f.risk === r)) return r;
  return "none";
}

export function ruleLimits(risk: Risk): Limits {
  const base: Limits = { memoryMb: 96, timeoutMs: 500, concurrency: 4, rps: 50 };
  if (risk === "memory") return { ...base, memoryMb: 64, concurrency: 2, rps: 20 };
  if (risk === "cpu") return { ...base, timeoutMs: 100, concurrency: 1, rps: 10 };
  if (risk === "traffic") return { ...base, timeoutMs: 300, concurrency: 2, rps: 20 };
  return base;
}

export function clamp(asked: Partial<Record<keyof Limits, unknown>>, fallback: Limits) {
  const limits = { ...fallback };
  const clamped: string[] = [];
  for (const k of KEYS) {
    const v = Number(asked[k]);
    if (asked[k] === undefined || asked[k] === "" || !Number.isFinite(v)) continue;
    limits[k] = Math.round(Math.min(CEILING[k], Math.max(FLOOR[k], v)));
    if (limits[k] !== Math.round(v)) clamped.push(`${k}: asked ${v}, plan allows ${limits[k]}`);
  }
  return { limits, clamped };
}

/** The model may only tighten what the rules chose, never loosen it. */
export function tighten(rules: Limits, model: Limits): Limits {
  const out = { ...rules };
  for (const k of KEYS) out[k] = Math.min(rules[k], model[k]);
  return out;
}
