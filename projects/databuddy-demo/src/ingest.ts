import { createHash, createHmac, randomBytes } from "node:crypto";
import { writeBatch, sqlite } from "./db.ts";
import { COUNTRIES, DEVICES, HOUR, LOAD_SITE_ID, NEW_RELEASE, SITES, type Row } from "./model.ts";
import { clock } from "./state.ts";

const SECRET = randomBytes(32);
export const dailySalt = (day: string) => createHmac("sha256", SECRET).update(day).digest("hex");

export function truncateIp(ip: string): string {
  if (ip.includes(":")) return ip.split(":").slice(0, 3).join(":") + "::";
  const p = ip.split(".");
  return p.length === 4 ? `${p[0]}.${p[1]}.${p[2]}.0` : "0.0.0.0";
}
export function visitorId(opts: { site: number; ip: string; ua: string; ts: number }): { vid: string; salt: string; ipUsed: string } {
  const day = new Date(opts.ts * 1000).toISOString().slice(0, 10);
  const salt = dailySalt(day);
  const ipUsed = truncateIp(opts.ip);
  const vid = createHash("sha256").update(`${salt}|${opts.site}|${ipUsed}|${opts.ua}`).digest("hex").slice(0, 16);
  return { vid, salt: salt.slice(0, 8) + "…", ipUsed };
}

const BOT = /bot|crawl|spider|headless|lighthouse|curl\/|python-requests|wget|monitor/i;
export function parseUa(ua: string): { bot: boolean; device: string } {
  if (BOT.test(ua)) return { bot: true, device: "other" };
  let device = "other";
  if (/iPhone|iPad/.test(ua)) device = "safari-ios";
  else if (/Android/.test(ua)) device = "chrome-android";
  else if (/Edg\//.test(ua)) device = "edge-windows";
  else if (/Firefox\//.test(ua)) device = "firefox-linux";
  else if (/Macintosh/.test(ua)) device = /Chrome\//.test(ua) ? "chrome-macos" : "safari-macos";
  else if (/Windows/.test(ua)) device = "chrome-windows";
  return { bot: false, device };
}

export type Reject = { i: number; reason: string };
export const stats = {
  requests: 0, accepted: 0, duplicates: 0, rateLimited: 0, flushes: 0, flushedRows: 0, lastBatch: 0, maxBatch: 0, flushMs: 0,
  rejected: {} as Record<string, number>,
  dropped: { bot: 0, dnt: 0 },
  badRequests: 0, serverErrors: 0, good: 0, total: 0,
};

const queue: Row[] = [];
export const queueDepth = () => queue.length;
export function flushNow() {
  if (!queue.length) return 0;
  const batch = queue.splice(0, queue.length);
  const t = performance.now();
  batch.sort((a, b) => a.ts - b.ts);
  const n = writeBatch(batch);
  stats.flushes++; stats.flushedRows += n; stats.lastBatch = batch.length; stats.maxBatch = Math.max(stats.maxBatch, batch.length);
  stats.flushMs = +(performance.now() - t).toFixed(1);
  return n;
}
setInterval(flushNow, 250).unref();

const seen = new Map<string, number>();
const sessions = new Map<string, number>();
const DEDUPE_MS = 10 * 60_000;
const bucket = new Map<number, { tokens: number; at: number }>();
export const LIMIT = { capacity: 12000, perSecond: 4000 };
function take(site: number, n: number): number {
  const now = Date.now();
  const b = bucket.get(site) ?? { tokens: LIMIT.capacity, at: now };
  b.tokens = Math.min(LIMIT.capacity, b.tokens + ((now - b.at) / 1000) * LIMIT.perSecond);
  b.at = now;
  bucket.set(site, b);
  if (b.tokens >= n) { b.tokens -= n; return 0; }
  return Math.ceil((n - b.tokens) / LIMIT.perSecond);
}
function sweep() {
  const now = Date.now();
  if (seen.size > 400_000) for (const [k, t] of seen) if (t < now) seen.delete(k);
  if (sessions.size > 300_000) sessions.clear();
}

export const EVENT_TYPES = new Set(["pageview", "signup", "error"]);
const reject = (out: Reject[], i: number, reason: string) => { out.push({ i, reason }); stats.rejected[reason] = (stats.rejected[reason] ?? 0) + 1; };

export type Ctx = { ip: string; ua: string; dnt: boolean };
export type Result = { status: number; body: any; headers?: Record<string, string> };

export function collect(payload: unknown, ctx: Ctx): Result {
  stats.requests++;
  const items = Array.isArray((payload as any)?.events) ? (payload as any).events : null;
  const keyIn = (payload as any)?.key;
  const site = SITES.find((s) => s.key === keyIn);
  if (!items || !site) {
    stats.badRequests++;
    return { status: !site ? 401 : 400, body: { error: !site ? "unknown site key" : "body must be {key, events: [...]}" } };
  }
  if (items.length === 0 || items.length > 1000) { stats.badRequests++; return { status: 400, body: { error: "send 1 to 1000 events per request" } }; }
  if (site.id === LOAD_SITE_ID && loadCount + items.length > LOAD_CAP) { return { status: 507, body: { error: "load-test sandbox is full; use Reset demo to clear it" } }; }
  const wait = take(site.id, items.length);
  if (wait) { stats.rateLimited++; return { status: 429, headers: { "retry-after": String(wait) }, body: { error: "rate limited", retryAfterSeconds: wait, limit: `${LIMIT.perSecond} events/s per site, burst ${LIMIT.capacity}` } }; }
  if (ctx.dnt) { stats.dropped.dnt += items.length; return { status: 202, body: { accepted: 0, duplicates: 0, dropped: items.length, droppedReason: "Do-Not-Track or Global Privacy Control header: nothing was stored", rejected: [] } }; }
  const ua = parseUa(ctx.ua);
  if (ua.bot) { stats.dropped.bot += items.length; return { status: 202, body: { accepted: 0, duplicates: 0, dropped: items.length, droppedReason: "automated user agent: nothing was stored", rejected: [] } }; }
  const rejected: Reject[] = [];
  let duplicates = 0, accepted = 0;
  const nowMs = Date.now();
  const lo = clock.now - 24 * HOUR, hi = clock.now + 300;
  const stamp = clock.now - 1;
  for (let i = 0; i < items.length; i++) {
    const e = items[i];
    if (!e || typeof e !== "object") { reject(rejected, i, "not an object"); continue; }
    const id = typeof e.id === "string" ? e.id : "";
    if (!id || id.length > 64) { reject(rejected, i, "id must be a string of 1 to 64 characters"); continue; }
    if (!EVENT_TYPES.has(e.type)) { reject(rejected, i, "unknown event type"); continue; }
    if (typeof e.path !== "string" || !e.path.startsWith("/") || e.path.length > 200) { reject(rejected, i, "path must start with / and be at most 200 characters"); continue; }
    const ts = e.ts === undefined ? stamp : Number(e.ts);
    if (!Number.isInteger(ts)) { reject(rejected, i, "ts must be whole epoch seconds"); continue; }
    if (ts < lo) { reject(rejected, i, "timestamp older than 24 hours"); continue; }
    if (ts > hi) { reject(rejected, i, "timestamp in the future"); continue; }
    const dk = `${site.id}:${id}`;
    const exp = seen.get(dk);
    if (exp && exp > nowMs) { duplicates++; continue; }
    seen.set(dk, nowMs + DEDUPE_MS);
    const { vid } = visitorId({ site: site.id, ip: ctx.ip, ua: ctx.ua, ts });
    const sk = `${site.id}:${vid}`;
    const last = sessions.get(sk);
    const s = last === undefined || ts - last > 1800 ? 1 : 0;
    sessions.set(sk, Math.max(ts, last ?? 0));
    const device = (DEVICES as readonly string[]).includes(ua.device) ? ua.device : "other";
    queue.push({
      id, site: site.id, ts, type: e.type, path: e.path,
      ref: typeof e.ref === "string" && e.ref.length < 80 ? e.ref : "direct",
      country: (COUNTRIES as readonly string[]).includes(e.country) ? e.country : "ZZ",
      device, release: typeof e.release === "string" && e.release.length < 20 ? e.release : NEW_RELEASE,
      vid, s: e.type === "pageview" ? s : 0, msg: typeof e.msg === "string" ? e.msg.slice(0, 200) : null,
    });
    accepted++;
  }
  if (site.id === LOAD_SITE_ID) loadCount += accepted;
  stats.accepted += accepted; stats.duplicates += duplicates;
  if (queue.length >= 2000) flushNow();
  sweep();
  return { status: 202, body: { accepted, duplicates, rejected, queued: queue.length } };
}

export function loadVerify(prefix: string, sent: number) {
  flushNow();
  const got = sqlite.query("SELECT COUNT(*) c, COUNT(DISTINCT id) d FROM events WHERE site=? AND id LIKE ?").get(LOAD_SITE_ID, prefix.replace(/[%_]/g, "") + "%") as { c: number; d: number };
  return { stored: got.c, distinct: got.d, sent };
}
export const LOAD_CAP = 250_000;
let loadCount = 0;
export function resetLoad() { loadCount = 0; seen.clear(); sessions.clear(); bucket.clear(); }
