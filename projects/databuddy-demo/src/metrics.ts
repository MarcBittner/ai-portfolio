const RING = 4000;
class Ring {
  v: number[] = [];
  i = 0;
  count = 0;
  slow = 0;
  add(ms: number, slowAt: number) { if (this.v.length < RING) this.v.push(ms); else { this.v[this.i] = ms; this.i = (this.i + 1) % RING; } this.count++; if (ms > slowAt) this.slow++; }
  q(p: number) { if (!this.v.length) return 0; const s = [...this.v].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; }
}
const rings = new Map<string, Ring>();
export const SLOW_MS = 100;
export function record(route: string, ms: number) {
  let r = rings.get(route);
  if (!r) rings.set(route, (r = new Ring()));
  r.add(ms, SLOW_MS);
}
export function routeStats() {
  return [...rings.entries()].map(([route, r]) => ({ route, count: r.count, p50: +r.q(0.5).toFixed(2), p95: +r.q(0.95).toFixed(2), p99: +r.q(0.99).toFixed(2), slow: r.slow })).sort((a, b) => b.count - a.count);
}
export function ringOf(route: string) { return rings.get(route); }
