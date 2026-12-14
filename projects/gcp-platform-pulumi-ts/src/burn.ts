export interface Win { name: string; minutes: number }
export interface Policy { severity: "page" | "ticket"; factor: number; long: Win; short: Win }

const w = (name: string, minutes: number): Win => ({ name, minutes });
const [M5, M30, H1, H6, D3] = [w("5m", 5), w("30m", 30), w("1h", 60), w("6h", 360), w("3d", 4320)];
export const POLICIES: Policy[] = [
  { severity: "page", factor: 14.4, long: H1, short: M5 },
  { severity: "page", factor: 6.0, long: H6, short: M30 },
  { severity: "ticket", factor: 1.0, long: D3, short: H6 },
];
export const SPAN = D3.minutes;

type Burst = [start: number, end: number, ratio: number];
export const SCENARIOS: Record<string, { service: string; title: string; background: number; bursts: Burst[]; expected: string }> = {
  "event-backlog": { service: "sdk-generator", title: "Dead-letter topic filling after a bad deploy", background: 0.0002, bursts: [[25, 0, 0.12]], expected: "page" },
  "artifact-brownout": { service: "docs-renderer", title: "Artifact writes to GCS failing for hours", background: 0.0002, bursts: [[240, 0, 0.009]], expected: "page" },
  "slow-leak": { service: "openapi-mock-server", title: "Small error rate that never goes away", background: 0.0016, bursts: [], expected: "ticket" },
  "short-blip": { service: "sdk-generator", title: "Three-minute Cloud Run cold-start blip, recovered", background: 0.0002, bursts: [[43, 40, 0.10]], expected: "none" },
  "quiet-peak": { service: "docs-renderer", title: "Release-day traffic peak, healthy", background: 0.0004, bursts: [], expected: "none" },
};

export function fsum(values: number[]): number {
  let sum = 0, c = 0;
  for (const x of values) {
    const t = sum + x;
    c += Math.abs(sum) >= Math.abs(x) ? sum - t + x : x - t + sum;
    sum = t;
  }
  return sum + c;
}

export function series(background: number, bursts: Burst[]): number[] {
  const out = new Array<number>(SPAN).fill(background);
  for (const [start, end, ratio] of bursts) for (let ago = end; ago < start; ago++) out[SPAN - 1 - ago] = ratio;
  return out;
}

const rate = (v: number[], win: Win) => fsum(v.slice(-win.minutes)) / win.minutes;
const round = (x: number, d: number) => Math.round(x * 10 ** d) / 10 ** d;

export function evaluate(values: number[], slo: number) {
  const budget = (100 - slo) / 100;
  const checks = POLICIES.map((p) => {
    const longBurn = rate(values, p.long) / budget, shortBurn = rate(values, p.short) / budget;
    return { severity: p.severity, factor: p.factor, long: p.long.name, short: p.short.name,
      long_burn: round(longBurn, 1), short_burn: round(shortBurn, 1), firing: longBurn > p.factor && shortBurn > p.factor };
  });
  const severity = checks.find((c) => c.firing)?.severity ?? "none";
  return { severity, checks, budget_spent_pct: round((fsum(values) / (budget * 30 * 24 * 60)) * 100, 1) };
}

export function run(name: string, slo = 99.9) {
  const s = SCENARIOS[name];
  const values = series(s.background, s.bursts);
  const hourly: number[] = [];
  for (let i = SPAN - 48 * 60; i < SPAN; i += 60) hourly.push(round((fsum(values.slice(i, i + 60)) / 60) * 100, 3));
  return { name, service: s.service, title: s.title, slo, expected: s.expected, hourly_error_pct: hourly, ...evaluate(values, slo) };
}
