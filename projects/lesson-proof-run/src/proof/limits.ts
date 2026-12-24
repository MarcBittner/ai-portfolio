import { type Val, type Trace, numText } from "./expr.ts";
import { type Frac, cmp, fmt, frac, isInt } from "./fraction.ts";
import type { Limits } from "./types.ts";

const THIRDS = [2, 3, 4];
export const GRADE_LIMITS: Record<number, Limits> = {
  2: { max: 1_000, belowZero: false, division: "even", denominators: THIRDS, decimalPlaces: 0 },
  3: { max: 10_000, belowZero: false, division: "even", denominators: [...THIRDS, 6, 8], decimalPlaces: 0 },
  4: { max: 1_000_000, belowZero: false, division: "remainder", denominators: [...THIRDS, 5, 6, 8, 10, 12, 100], decimalPlaces: 2 },
  5: { max: 1_000_000_000, belowZero: false, division: "fraction", denominators: "to100", decimalPlaces: 3 },
  6: { max: 1_000_000_000, belowZero: true, division: "fraction", denominators: "to100", decimalPlaces: 6 },
};

const LOOSE = ["even", "remainder", "fraction"] as const;

/** A lesson may ask for tighter limits than its grade. It can never loosen them: a model wrote it. */
export function limitsFor(grade: number, own: Partial<Limits> = {}): Limits | null {
  const g = GRADE_LIMITS[grade];
  if (!g) return null;
  const den = own.denominators;
  return {
    max: typeof own.max === "number" ? Math.min(g.max, own.max) : g.max,
    belowZero: g.belowZero && own.belowZero !== false,
    division: own.division && LOOSE.indexOf(own.division) >= 0 ? LOOSE[Math.min(LOOSE.indexOf(own.division), LOOSE.indexOf(g.division))]! : g.division,
    denominators: Array.isArray(den) ? den.filter((d) => allowed(g, BigInt(Math.trunc(Number(d) || 0)))) : g.denominators,
    decimalPlaces: typeof own.decimalPlaces === "number" ? Math.min(g.decimalPlaces, own.decimalPlaces) : g.decimalPlaces,
  };
}

const allowed = (l: Limits, d: bigint) => (l.denominators === "to100" ? d >= 1n && d <= 100n : l.denominators.some((x) => BigInt(x) === d));

/** The first limit that the numbers of one side break, or null. */
export function breaksLimit(l: Limits, grade: number, trace: Trace, result: Val): string | null {
  const g = `Grade ${grade}`;
  const size = (v: Frac): string | null => {
    if (!l.belowZero && v.n < 0n) return `${fmt(v)} is below zero. ${g} has no numbers below zero.`;
    const abs = v.n < 0n ? { n: -v.n, d: v.d } : v;
    if (cmp(abs, frac(l.max)) > 0) return `${fmt(v)} is too large. ${g} stops at ${fmt(frac(l.max))}.`;
    return null;
  };
  for (const { num, v } of trace.literals) {
    const s = size(v);
    if (s) return s;
    if (num.den && num.den !== 1n && !allowed(l, num.den)) return `${numText(num)} has the denominator ${num.den}. ${g} does not use it.`;
    if (num.places > l.decimalPlaces) return `${numText(num)} has ${num.places} decimal places. ${g} ${l.decimalPlaces ? `stops at ${l.decimalPlaces}` : "has no decimals"}.`;
  }
  for (const v of [...trace.values, result]) {
    const s = size(v.v);
    if (s) return s;
  }
  if (l.division === "even") {
    for (const { a, b } of trace.divisions) {
      if (isInt(a) && isInt(b) && a.n % b.n !== 0n) return `${fmt(a)} ÷ ${fmt(b)} does not come out even: ${a.n / b.n} remainder ${a.n % b.n}. This lesson has no remainders.`;
    }
    if (result.rem && result.rem.r.n !== 0n) return `This lesson has no remainders.`;
  }
  return null;
}
