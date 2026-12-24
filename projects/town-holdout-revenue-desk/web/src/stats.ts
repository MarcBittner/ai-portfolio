/** Regularised incomplete beta function by continued fraction (Lentz). */
function beta(x: number, a: number, b: number): number {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  if (x > (a + 1) / (a + b + 2)) return 1 - beta(1 - x, b, a);
  const front = Math.exp(logGamma(a + b) - logGamma(a) - logGamma(b) + a * Math.log(x) + b * Math.log(1 - x)) / a;
  const tiny = 1e-300;
  let c = 1, d = 1 / Math.max(1 - ((a + b) * x) / (a + 1), tiny), f = d;
  for (let m = 1; m < 300; m++) {
    const steps = [(m * (b - m) * x) / ((a + 2 * m - 1) * (a + 2 * m)), (-(a + m) * (a + b + m) * x) / ((a + 2 * m) * (a + 2 * m + 1))];
    let change = 1;
    for (const s of steps) {
      d = 1 / (1 + s * d || tiny);
      c = 1 + s / c || tiny;
      change = c * d;
      f *= change;
    }
    if (Math.abs(change - 1) < 1e-13) break;
  }
  return front * f;
}

function logGamma(z: number): number {
  const g = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  const t = z + 5.5 - (z + 0.5) * Math.log(z + 5.5);
  return Math.log((2.5066282746310005 * g.reduce((s, v, i) => s + v / (z + 1 + i), 1.000000000190015)) / z) - t;
}

const tCdf = (t: number, df: number) => (t < 0 ? 0.5 * beta(df / (df + t * t), df / 2, 0.5) : 1 - 0.5 * beta(df / (df + t * t), df / 2, 0.5));

export function tQuantile(p: number, df: number): number {
  let lo = -1, hi = 1;
  while (tCdf(lo, df) > p) lo *= 2;
  while (tCdf(hi, df) < p) hi *= 2;
  for (let i = 0; i < 100; i++) {
    const mid = (lo + hi) / 2;
    if (tCdf(mid, df) < p) lo = mid; else hi = mid;
  }
  return (lo + hi) / 2;
}

export function interval(d: number[], level: number) {
  const n = d.length;
  const mean = d.reduce((a, b) => a + b, 0) / n;
  const sd = Math.sqrt(d.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1));
  const half = (sd / Math.sqrt(n)) * tQuantile((1 + level) / 2, n - 1);
  return { mean, sd, lo: mean - half, hi: mean + half };
}

/** Pairs needed to notice a true win of `size` four times in five, at this confidence. */
export function pairsNeeded(sd: number, size: number, level: number): number {
  const z = tQuantile((1 + level) / 2, 1e6) + 0.8416;
  return Math.ceil(((z * sd) / size) ** 2);
}
