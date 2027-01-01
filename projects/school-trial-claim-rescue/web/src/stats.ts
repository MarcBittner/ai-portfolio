/** Statistics for a trial that assigns whole schools, in student standard deviations. */

function lgamma(x: number): number {
  const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  let y = x, ser = 1.000000000190015;
  const t = x + 5.5 - (x + 0.5) * Math.log(x + 5.5);
  for (const v of c) ser += v / ++y;
  return -t + Math.log((2.5066282746310005 * ser) / x);
}

function betaFraction(a: number, b: number, x: number): number {
  const tiny = 1e-300;
  const keep = (v: number) => (Math.abs(v) < tiny ? tiny : v);
  let c = 1, d = 1 / keep(1 - ((a + b) * x) / (a + 1)), h = d;
  for (let m = 1; m < 5000; m++) {
    for (const num of [
      (m * (b - m) * x) / ((a + 2 * m - 1) * (a + 2 * m)),
      (-(a + m) * (a + b + m) * x) / ((a + 2 * m) * (a + 2 * m + 1)),
    ]) {
      d = 1 / keep(1 + num * d);
      c = keep(1 + num / c);
      h *= d * c;
    }
    if (Math.abs(d * c - 1) < 1e-13) break;
  }
  return h;
}

function incompleteBeta(a: number, b: number, x: number): number {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const front = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1 - x));
  return x < (a + 1) / (a + b + 2) ? (front * betaFraction(a, b, x)) / a : 1 - (front * betaFraction(b, a, 1 - x)) / b;
}

export function tCdf(t: number, df: number): number {
  const tail = incompleteBeta(df / 2, 0.5, df / (df + t * t)) / 2;
  return t > 0 ? 1 - tail : tail;
}

export function tQuantile(p: number, df: number): number {
  let lo = -700, hi = 700;
  for (let i = 0; i < 90; i++) {
    const mid = (lo + hi) / 2;
    if (tCdf(mid, df) < p) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

/** Smallest effect found with 80% power in a two-sided 5% test. */
export function mdes(se: number, df: number): number | null {
  return df >= 1 && Number.isFinite(se) ? (tQuantile(0.975, df) + tQuantile(0.8, df)) * se : null;
}

/** Chance of a significant result in the expected direction. Uses the same shifted t as mdes. */
export function power(effect: number, se: number, df: number): number {
  return df >= 1 && Number.isFinite(se) ? tCdf(effect / se - tQuantile(0.975, df), df) : 0;
}

export interface SchoolSize { block: string; tool: boolean; n: number }

/** Precision-weighted difference with a constant for each district; r2 are shares explained by earlier scores. */
export function standardError(schools: SchoolSize[], icc: number, r2School: number, r2Student: number) {
  const blocks = new Map<string, { t: number; c: number; j: number }>();
  for (const s of schools) {
    if (s.n <= 0) continue;
    const b = blocks.get(s.block) ?? { t: 0, c: 0, j: 0 };
    b[s.tool ? "t" : "c"] += 1 / (icc * (1 - r2School) + ((1 - icc) * (1 - r2Student)) / s.n);
    b.j++;
    blocks.set(s.block, b);
  }
  let info = 0, j = 0, used = 0;
  for (const b of blocks.values()) {
    if (!b.t || !b.c) continue;
    info += (b.t * b.c) / (b.t + b.c);
    j += b.j;
    used++;
  }
  return { se: info ? 1 / Math.sqrt(info) : Infinity, df: j - used - 2 };
}

/** Share of fall-score variance that lies between schools of one district (one-way analysis of variance). */
export function icc(schools: { block: string; scores: number[] }[]): number {
  const blocks = new Map<string, number[][]>();
  for (const s of schools) if (s.scores.length) blocks.set(s.block, [...(blocks.get(s.block) ?? []), s.scores]);
  let ssb = 0, ssw = 0, dfb = 0, dfw = 0, total = 0, squares = 0;
  for (const group of blocks.values()) {
    const n = group.reduce((a, g) => a + g.length, 0);
    const grand = group.flat().reduce((a, v) => a + v, 0) / n;
    for (const g of group) {
      const m = g.reduce((a, v) => a + v, 0) / g.length;
      ssb += g.length * (m - grand) ** 2;
      for (const v of g) ssw += (v - m) ** 2;
      squares += g.length ** 2 / n;
    }
    total += n;
    dfb += group.length - 1;
    dfw += n - group.length;
  }
  if (!dfb || !dfw) return 0;
  const within = ssw / dfw;
  const between = Math.max(0, (ssb / dfb - within) / ((total - squares) / dfb));
  return between + within ? between / (between + within) : 0;
}
