import { describe, expect, test, beforeEach } from "bun:test";
import { app } from "../src/server.ts";
import { collect, parseUa, truncateIp, visitorId } from "../src/ingest.ts";
import { investigate, series } from "../src/detect.ts";
import { perf } from "../src/perf.ts";
import { resetDemo, advance, setFlag, clock } from "../src/state.ts";
import { sqlite } from "../src/db.ts";
import { NOW0, HOUR } from "../src/model.ts";

const ctx = { ip: "198.51.100.9", ua: "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) Version/17 Safari/605", dnt: false };
const ev = (id: string, extra: object = {}) => ({ id, type: "pageview", path: "/", ...extra });
const post = (body: unknown, headers: Record<string, string> = {}) => app.handle(new Request("http://x/api/collect", { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) }));

beforeEach(() => { resetDemo(); });

describe("seed and rollups", () => {
  test("rollups equal the raw table", () => {
    const raw = sqlite.query("SELECT country, COUNT(*) n FROM events WHERE site=1 AND type='pageview' GROUP BY country ORDER BY country").all();
    const roll = sqlite.query("SELECT country, SUM(n) n FROM r_country WHERE site=1 AND type='pageview' GROUP BY country ORDER BY country").all();
    expect(roll).toEqual(raw);
    const s1 = sqlite.query("SELECT SUM(s) s FROM events WHERE site=1 AND type='pageview'").get() as any;
    const s2 = sqlite.query("SELECT SUM(s) s FROM r_total WHERE site=1 AND type='pageview'").get() as any;
    expect(s2.s).toBe(s1.s);
  });
  test("perf variants return identical answers and the rollup reads far fewer rows", () => {
    const r = perf(7);
    expect(r.match).toBe(true);
    expect(r.variants[2].rowsRead).toBeLessThan(r.variants[0].rowsRead / 20);
    expect(r.variants[0].plan.join(" ")).toContain("PRIMARY KEY (site=?)");
    expect(r.variants[1].plan.join(" ")).toContain("ts>?");
  });
});

describe("ingestion", () => {
  test("accepts, dedupes by id, rejects bad events with a reason", async () => {
    const r1 = collect({ key: "pk_demo_lumen", events: [ev("t-1"), ev("t-1"), ev("t-2", { path: "x" }), ev("t-3", { type: "nope" }), ev("t-4", { ts: 5 })] }, ctx);
    expect(r1.status).toBe(202);
    expect(r1.body.accepted).toBe(1);
    expect(r1.body.duplicates).toBe(1);
    expect(r1.body.rejected.map((x: any) => x.reason)).toEqual(["path must start with / and be at most 200 characters", "unknown event type", "timestamp older than 24 hours"]);
  });
  test("unknown key is 401, empty batch is 400", () => {
    expect(collect({ key: "x", events: [ev("a")] }, ctx).status).toBe(401);
    expect(collect({ key: "pk_demo_lumen", events: [] }, ctx).status).toBe(400);
  });
  test("bots and Do Not Track are dropped, nothing stored", () => {
    const before = (sqlite.query("SELECT COUNT(*) c FROM events").get() as any).c;
    expect(collect({ key: "pk_demo_lumen", events: [ev("b-1")] }, { ...ctx, ua: "Googlebot/2.1" }).body.dropped).toBe(1);
    expect(collect({ key: "pk_demo_lumen", events: [ev("b-2")] }, { ...ctx, dnt: true }).body.dropped).toBe(1);
    expect((sqlite.query("SELECT COUNT(*) c FROM events").get() as any).c).toBe(before);
  });
  test("rate limit answers 429 with Retry-After", () => {
    let last: any = null;
    for (let i = 0; i < 20; i++) last = collect({ key: "pk_demo_loadtest", events: Array.from({ length: 1000 }, (_, k) => ev(`rl-${i}-${k}`)) }, ctx);
    expect(last.status).toBe(429);
    expect(Number(last.headers["retry-after"])).toBeGreaterThan(0);
  });
  test("HTTP route stores a row readable through /api/event", async () => {
    const res = await post({ key: "pk_demo_lumen", events: [ev("http-1", { country: "DE" })] }, { "x-demo-ua": ctx.ua });
    expect(res.status).toBe(202);
    const row: any = await (await app.handle(new Request("http://x/api/event?key=pk_demo_lumen&id=http-1"))).json();
    expect(row.country).toBe("DE");
    expect(row.vid).toMatch(/^[0-9a-f]{16}$/);
    expect(JSON.stringify(row)).not.toContain("198.51.100");
  });
});

describe("privacy", () => {
  test("visitor id rotates by day and by site, ignores the last IP octet, and never contains the IP", () => {
    const base = { site: 1, ip: "203.0.113.77", ua: "UA", ts: Date.UTC(2026, 11, 10, 12) / 1000 };
    const a = visitorId(base), b = visitorId({ ...base, ts: base.ts + 86400 }), c = visitorId({ ...base, site: 2 }), d = visitorId({ ...base, ip: "203.0.113.200" });
    expect(new Set([a.vid, b.vid, c.vid]).size).toBe(3);
    expect(d.vid).toBe(a.vid);
    expect(a.vid).not.toContain("203");
    expect(truncateIp("203.0.113.77")).toBe("203.0.113.0");
  });
  test("user agent classes", () => {
    expect(parseUa("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1)").device).toBe("safari-ios");
    expect(parseUa("curl/8.4").bot).toBe(true);
  });
});

describe("investigation", () => {
  test("finds the injected incident in the right slice and calls the traffic spike benign", () => {
    const r = investigate();
    expect(r.incident?.status).toBe("open");
    expect(r.incident?.top.device).toBe("safari-ios");
    expect(r.incident?.top.release).toBe("2.41.0");
    expect(r.incident?.topShare).toBeGreaterThan(0.9);
    expect(r.incident?.errors[0].msg).toContain("reading 'mount'");
    expect(r.incident?.deploy?.release).toBe("2.41.0");
    expect(r.incident?.aggregate.alerts).toBe(false);
    expect(r.spike?.benign).toBe(true);
    expect(r.spike?.ref).toBe("news.ycombinator.com");
  });
  test("no false alarm on the quiet day before", () => {
    const pts = series("signups", NOW0 - 48 * HOUR, NOW0 - 30 * HOUR);
    expect(pts.filter((p) => Math.abs(p.z) >= 4).length).toBe(0);
  });
  test("applying the flag exclusion and advancing the clock resolves the incident", () => {
    setFlag(true, ["safari-ios"]);
    expect(advance(3)).toBe(3);
    expect(clock.now).toBe(NOW0 + 3 * HOUR);
    const r = investigate();
    expect(r.incident?.status).toBe("resolved");
  });
  test("without the fix the incident stays open", () => {
    advance(3);
    expect(investigate().incident?.status).toBe("open");
  });
  test("reset restores the seed exactly", () => {
    const n = (sqlite.query("SELECT COUNT(*) c FROM events").get() as any).c;
    setFlag(true, ["safari-ios"]); advance(2);
    resetDemo();
    expect((sqlite.query("SELECT COUNT(*) c FROM events").get() as any).c).toBe(n);
    expect(clock.now).toBe(NOW0);
  });
});
