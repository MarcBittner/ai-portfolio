import { BROKEN_DEVICE, COUNTRIES, DAY, DEVICES, HOUR, NEW_RELEASE, PATHS, ROLLOUT_HOUR, SEED_START, SITE_ID, SPIKE_END, SPIKE_START, rng, type Row } from "./model.ts";

export type FlagState = { on: boolean; excludeDevices: string[] };
const W_COUNTRY = [0.36, 0.1, 0.09, 0.13, 0.06, 0.08, 0.06, 0.05, ...[]].slice(0, COUNTRIES.length);
const W_DEVICE = [0.2, 0.15, 0.09, 0.28, 0.14, 0.05, 0.09];
const W_REF = [0.34, 0.38, 0, 0.14, 0.14];
const W_PATH = [0.3, 0.16, 0.18, 0.08, 0.08, 0.06, 0.06, 0.08];
const NOISE_ERRORS = ["ResizeObserver loop limit exceeded", "NetworkError when attempting to fetch resource", "Script error.", "Failed to load resource: 502"];
export const BUG_MSG = "TypeError: Cannot read properties of undefined (reading 'mount')";

function pick<T>(items: readonly T[], w: number[], u: number): T {
  let t = 0;
  for (const x of w) t += x;
  let c = u * t;
  for (let i = 0; i < items.length; i++) { c -= w[i]; if (c < 0) return items[i]; }
  return items[items.length - 1];
}

export function sessionsFor(hour: number): number {
  const hod = (hour % DAY) / HOUR;
  const dow = new Date(hour * 1000).getUTCDay();
  const curve = 0.62 + 0.38 * Math.cos(((hod - 15) / 24) * 2 * Math.PI);
  return 850 * curve * (dow === 0 || dow === 6 ? 0.72 : 1);
}

export function generateHour(hour: number, flag: FlagState, site = SITE_ID): Row[] {
  const r = rng(hour ^ 0x9e3779b1);
  const rows: Row[] = [];
  const base = sessionsFor(hour);
  const spike = hour >= SPIKE_START && hour < SPIKE_END;
  const nSess = Math.round(base * (0.9 + r() * 0.2));
  const nSpike = spike ? Math.round(base * 1.9) : 0;
  const release = hour >= ROLLOUT_HOUR ? NEW_RELEASE : "2.40.3";
  let seq = 0;
  const mk = (ts: number, o: Partial<Row> & Pick<Row, "type" | "path" | "ref" | "country" | "device" | "vid" | "s">): Row => ({
    id: `${hour.toString(36)}-${(seq++).toString(36)}`, site, ts: Math.min(ts, hour + HOUR - 1), release, msg: null, ...o,
  });
  for (let i = 0; i < nSess + nSpike; i++) {
    const hn = i >= nSess;
    const u = [r(), r(), r(), r(), r(), r(), r(), r(), r()];
    const country = hn ? pick(COUNTRIES, [0.5, 0.2, 0.2, 0.1, 0, 0, 0, 0], u[0]) : pick(COUNTRIES, W_COUNTRY, u[0]);
    const device = hn ? pick(DEVICES, [0.3, 0.35, 0.1, 0, 0, 0.25, 0], u[1]) : pick(DEVICES, W_DEVICE, u[1]);
    const ref = hn ? "news.ycombinator.com" : pick(["direct", "google", "news.ycombinator.com", "twitter", "newsletter"] as const, W_REF, u[2]);
    const vid = Math.floor(u[3] * 2 ** 40).toString(36) + i.toString(36);
    const t0 = hour + Math.floor(r() * (HOUR - 200));
    const nPv = 1 + Math.floor(-Math.log(1 - u[4] * 0.97) * 1.6);
    let t = t0;
    const buggy = release === NEW_RELEASE && device === BROKEN_DEVICE && flag.on && !flag.excludeDevices.includes(device);
    for (let k = 0; k < nPv; k++) {
      const path = k === 0 && hn ? "/blog/launch" : pick(PATHS, W_PATH, r());
      rows.push(mk(t, { type: "pageview", path, ref, country, device, vid, s: k === 0 ? 1 : 0 }));
      t += 12 + Math.floor(r() * 50);
    }
    const wantsSignup = u[5] < 0.082;
    if (wantsSignup && !(buggy && u[6] < 0.95)) rows.push(mk(t, { type: "signup", path: "/signup", ref, country, device, vid, s: 0 }));
    if (buggy && u[7] < 0.5) rows.push(mk(t + 1, { type: "error", path: "/signup", ref, country, device, vid, s: 0, msg: BUG_MSG }));
    else if (u[8] < 0.011) rows.push(mk(t + 1, { type: "error", path: pick(PATHS, W_PATH, r()), ref, country, device, vid, s: 0, msg: NOISE_ERRORS[Math.floor(r() * NOISE_ERRORS.length)] }));
  }
  return rows;
}

export const SEED_FLAG: FlagState = { on: true, excludeDevices: [] };
export function seedHours(until: number): number[] {
  const hs: number[] = [];
  for (let h = SEED_START; h < until; h += HOUR) hs.push(h);
  return hs;
}
