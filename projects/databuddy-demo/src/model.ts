export const SITE_ID = 1;
export const LOAD_SITE_ID = 2;
export const SITES = [
  { id: SITE_ID, key: "pk_demo_lumen", name: "Lumen Notes", domain: "lumen.example" },
  { id: LOAD_SITE_ID, key: "pk_demo_loadtest", name: "Load test sandbox", domain: "load.example" },
];
export const HOUR = 3600;
export const DAY = 86400;
export const SEED_DAYS = 14;
// The demo clock stands still at Fri 2026-12-11 17:00 UTC until someone advances it.
export const NOW0 = Date.UTC(2026, 11, 11, 17, 0, 0) / 1000;
export const SEED_START = NOW0 - SEED_DAYS * DAY;
export const ROLLOUT_HOUR = Date.UTC(2026, 11, 11, 9, 0, 0) / 1000;
export const SPIKE_START = Date.UTC(2026, 11, 11, 11, 0, 0) / 1000;
export const SPIKE_END = Date.UTC(2026, 11, 11, 14, 0, 0) / 1000;

export const TYPES = ["pageview", "signup", "error"] as const;
export type EventType = (typeof TYPES)[number];
export const COUNTRIES = ["US", "DE", "GB", "IN", "FR", "BR", "CA", "JP"] as const;
export const DEVICES = ["chrome-windows", "chrome-macos", "safari-macos", "safari-ios", "chrome-android", "firefox-linux", "edge-windows"] as const;
export const REFS = ["direct", "google", "news.ycombinator.com", "twitter", "newsletter"] as const;
export const PATHS = ["/", "/pricing", "/docs", "/docs/sync", "/blog/launch", "/blog/offline-mode", "/changelog", "/signup"] as const;
export const RELEASES = ["2.40.3", "2.41.0"] as const;
export const NEW_RELEASE = "2.41.0";
export const FLAG_KEY = "checkout-v2";
export const BROKEN_DEVICE = "safari-ios";

export type Row = {
  id: string; site: number; ts: number; type: string; path: string; ref: string;
  country: string; device: string; release: string; vid: string; s: number; msg: string | null;
};

export const hourOf = (ts: number) => ts - (ts % HOUR);
export const fmtHour = (ts: number) => new Date(ts * 1000).toISOString().slice(5, 16).replace("T", " ");

export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
