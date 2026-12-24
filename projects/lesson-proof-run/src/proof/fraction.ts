/** Exact numbers. Every value is numerator over denominator in lowest terms, denominator above zero. */
export type Frac = { readonly n: bigint; readonly d: bigint };

/** Input this module will not work out, such as 10^999999999. The line is then not checked, never passed. */
export class Refused extends Error {}

const MAX = 1n << 4096n;
const abs = (x: bigint) => (x < 0n ? -x : x);

function gcd(a: bigint, b: bigint): bigint {
  while (b) [a, b] = [b, a % b];
  return a;
}

export function frac(n: bigint | number, d: bigint | number = 1n): Frac {
  let a = BigInt(n);
  let b = BigInt(d);
  if (b === 0n) throw new RangeError("divide by zero");
  if (b < 0n) [a, b] = [-a, -b];
  if (abs(a) > MAX || b > MAX) throw new Refused("the number is too long");
  const g = gcd(abs(a), b);
  return { n: a / g, d: b / g };
}

export const add = (a: Frac, b: Frac) => frac(a.n * b.d + b.n * a.d, a.d * b.d);
export const sub = (a: Frac, b: Frac) => frac(a.n * b.d - b.n * a.d, a.d * b.d);
export const mul = (a: Frac, b: Frac) => frac(a.n * b.n, a.d * b.d);
export const div = (a: Frac, b: Frac) => frac(a.n * b.d, a.d * b.n);
export const neg = (a: Frac): Frac => ({ n: -a.n, d: a.d });
export const cmp = (a: Frac, b: Frac) => {
  const x = a.n * b.d - b.n * a.d;
  return x < 0n ? -1 : x > 0n ? 1 : 0;
};
export const eq = (a: Frac, b: Frac) => a.n === b.n && a.d === b.d;
export const isInt = (a: Frac) => a.d === 1n;

export function pow(a: Frac, b: Frac): Frac {
  if (!isInt(b) || b.n < 0n || b.n > 20n) throw new Refused("powers above 20 are not worked out");
  let r = frac(1);
  for (let i = 0n; i < b.n; i++) r = mul(r, a);
  return r;
}

/** Rounds half away from zero to a multiple of 10^place (place may be negative). */
export function roundTo(a: Frac, place: number): Frac {
  const unit = place >= 0 ? frac(10n ** BigInt(place)) : frac(1, 10n ** BigInt(-place));
  const q = div(a, unit);
  const twice = abs(q.n) * 2n + q.d;
  const whole = twice / (2n * q.d);
  return mul(frac(q.n < 0n ? -whole : whole), unit);
}

const group = (s: string) => (s.length > 3 ? s.replace(/\B(?=(\d{3})+$)/g, ",") : s);

export function fmt(a: Frac, decimal = false): string {
  const sign = a.n < 0n ? "−" : "";
  const n = abs(a.n);
  if (a.d === 1n) return sign + group(n.toString());
  if (decimal) {
    for (let k = 1n; k <= 9n; k++) {
      const p = 10n ** k;
      if (p % a.d === 0n) {
        const digits = ((n * p) / a.d).toString().padStart(Number(k) + 1, "0");
        return `${sign}${group(digits.slice(0, -Number(k)))}.${digits.slice(-Number(k))}`;
      }
    }
  }
  const whole = n / a.d;
  return `${sign}${whole ? `${group(whole.toString())} ` : ""}${n % a.d}/${a.d}`;
}
