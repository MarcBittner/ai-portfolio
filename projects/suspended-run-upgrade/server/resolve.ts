import { createHash } from "node:crypto";

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type Dict = { [key: string]: Json };

const ONE = /^\{\{\s*([\w.]+)\s*\}\}$/;
const EACH = /\{\{\s*([\w.]+)\s*\}\}/g;

export class Missing extends Error {
  constructor(readonly path: string) {
    super(`{{${path}}} has no value`);
  }
}

/** Paths named in a value, such as "sum.amount" in "${{sum.amount}}". */
export function refs(value: Json | undefined): string[] {
  if (typeof value === "string") return [...value.matchAll(EACH)].map((m) => m[1]);
  if (Array.isArray(value)) return value.flatMap(refs);
  if (value && typeof value === "object") return Object.values(value).flatMap(refs);
  return [];
}

export function lookUp(path: string, from: Dict): Json | undefined {
  let at: Json | undefined = from;
  for (const part of path.split(".")) {
    if (!at || typeof at !== "object" || Array.isArray(at) || !Object.hasOwn(at, part)) return undefined;
    at = at[part];
  }
  return at;
}

const asText = (v: Json) => (typeof v === "number" ? (Number.isInteger(v) ? String(v) : v.toFixed(2)) : typeof v === "string" ? v : JSON.stringify(v));

/** Fills in {{paths}}. A path without a value throws, unless `later` says what to write in its place. */
export function fill<T extends Json>(value: T, from: Dict, later?: (path: string) => string): T {
  const walk = (v: Json): Json => {
    if (typeof v === "string") {
      const whole = ONE.exec(v);
      const get = (path: string): Json => {
        const found = lookUp(path, from);
        if (found !== undefined && found !== null) return found;
        if (later) return later(path);
        throw new Missing(path);
      };
      return whole ? get(whole[1]) : v.replace(EACH, (_, path: string) => asText(get(path)));
    }
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]));
    return v;
  };
  return walk(value) as T;
}

/** The same text for the same value, whatever the order of its keys. */
export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    const pairs = Object.entries(value).filter(([, v]) => v !== undefined).sort(([a], [b]) => (a < b ? -1 : 1));
    return `{${pairs.map(([k, v]) => `${JSON.stringify(k)}:${canonical(v)}`).join(",")}}`;
  }
  return JSON.stringify(value ?? null);
}

export const same = (a: unknown, b: unknown) => canonical(a) === canonical(b);
export const hash = (value: unknown) => createHash("sha256").update(canonical(value)).digest("hex").slice(0, 16);
