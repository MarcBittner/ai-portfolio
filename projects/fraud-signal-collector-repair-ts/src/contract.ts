import type { Row } from "./extract.ts";
import type { FieldKind } from "./sources.ts";

export const MIN_ROWS = 3;

export const priceOf = (s: string): number => {
  const m = /\d[\d,]*(?:\.\d+)?/.exec(s);
  return m ? Number(m[0].replaceAll(",", "")) : NaN;
};

export const norm = (kind: FieldKind, s: string): string => (kind === "price" ? String(priceOf(s)) : s.trim().toLowerCase());

const median = (xs: number[]): number => {
  const s = [...xs].sort((a, b) => a - b);
  return s.length ? s[Math.floor(s.length / 2)] : NaN;
};

export interface Verdict {
  ok: boolean;
  failures: string[];
}

export function check(rows: Row[], kinds: Record<string, FieldKind>, lastGood: Row[]): Verdict {
  const failures: string[] = [];
  if (rows.length < MIN_ROWS) failures.push(`only ${rows.length} rows extracted, expected at least ${MIN_ROWS}`);
  for (const [field, kind] of Object.entries(kinds)) {
    const vals = rows.map((r) => r[field] ?? "");
    const empty = vals.filter((v) => !v.trim()).length;
    if (rows.length && empty) failures.push(`${field}: ${empty} of ${rows.length} rows empty`);
    if (kind === "url") {
      const bad = vals.filter((v) => v && !/^https?:\/\/\S+$/.test(v)).length;
      if (bad) failures.push(`${field}: ${bad} values are not URLs`);
    }
    if (kind === "price") {
      const nums = vals.filter(Boolean).map(priceOf);
      if (nums.some((n) => !(n > 0 && n < 100000))) failures.push(`${field}: a value is not a plausible price`);
      const before = median(lastGood.map((r) => priceOf(r[field] ?? "")).filter((n) => n > 0));
      const now = median(nums.filter((n) => n > 0));
      if (before > 0 && now > 0 && (now / before > 5 || now / before < 0.2)) {
        failures.push(`${field}: median moved from ${before} to ${now} against the last good batch`);
      }
    }
  }
  return { ok: failures.length === 0, failures };
}
