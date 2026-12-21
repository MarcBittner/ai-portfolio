import { createHash } from "node:crypto";
import { authorize, KeyRegistry, type Statement } from "./auth.ts";
import { ReadThroughCache } from "./cache.ts";
import { RateLimiter, SharedStore } from "./limiter.ts";
import { compose, reply, type Ctx, type Middleware } from "./middleware.ts";

export const PLAN_LIMIT = { free: 5, pro: 50 } as const;

export const DEMO_KEYS = [
  { key: "key_free_acme", tenant: "acme", plan: "free" as const, note: "free plan: 5 requests/s, read only" },
  { key: "key_pro_globex", tenant: "globex", plan: "pro" as const, note: "pro plan: 50 requests/s, may export, not restricted places" },
];

const POLICIES: Record<string, Statement[]> = {
  free: [
    { effect: "allow", actions: ["geocode:read"], resources: ["places/*"] },
    { effect: "deny", actions: ["geocode:export"], resources: ["*"] },
  ],
  pro: [
    { effect: "allow", actions: ["geocode:*"], resources: ["places/*"] },
    { effect: "deny", actions: ["geocode:*"], resources: ["places/restricted-*"] },
  ],
};

export interface Geocode {
  q: string;
  lat: number;
  lng: number;
}

export function createApp(opts: { clock: () => number; nodes?: number; upstreamMs?: number }) {
  const nodes = opts.nodes ?? 3;
  const store = new SharedStore();
  const limiters = Array.from({ length: nodes }, (_, i) => new RateLimiter(store, opts.clock, `node-${i + 1}`));
  const registry = new KeyRegistry();
  for (const k of DEMO_KEYS) registry.register(k.key, { tenant: k.tenant, keyId: k.key.slice(0, 8), plan: k.plan, policy: POLICIES[k.plan]! });
  const cache = new ReadThroughCache<Geocode>(opts.clock, 5000, 30000);
  const upstream = { calls: 0 };
  let rr = 0;
  let upstreamDown = false;

  const loadUpstream = async (q: string): Promise<Geocode> => {
    upstream.calls++;
    await new Promise((r) => setTimeout(r, opts.upstreamMs ?? 60));
    if (upstreamDown) throw new Error("upstream unavailable");
    const h = createHash("sha256").update(q).digest();
    return { q, lat: Math.round(((h[0]! / 255) * 140 - 70) * 1e4) / 1e4, lng: Math.round(((h[1]! / 255) * 340 - 170) * 1e4) / 1e4 };
  };

  const chain: Middleware[] = [
    {
      name: "authenticate",
      run: async (ctx, next) => {
        const raw = ctx.headers["x-api-key"];
        const p = registry.lookup(raw);
        if (!p) {
          reply(ctx, 401, { error: raw ? "unknown API key" : "missing X-API-Key header" });
          return "401 rejected";
        }
        ctx.tenant = p.tenant;
        ctx.keyId = p.keyId;
        ctx.plan = p.plan;
        ctx.policy = p.policy;
        await next();
        return `tenant ${p.tenant} (${p.plan})`;
      },
    },
    {
      name: "authorize",
      run: async (ctx, next) => {
        const action = ctx.method === "POST" && ctx.path === "/v1/export" ? "geocode:export" : "geocode:read";
        const q = new URL("http://x" + ctx.path + (ctx.headers["x-query"] ? "?" + ctx.headers["x-query"] : "")).searchParams.get("q") ?? "";
        const d = authorize(ctx.policy ?? [], action, `places/${q}`);
        if (!d.allowed) {
          reply(ctx, 403, { error: "forbidden", action, resource: `places/${q}`, reason: d.reason });
          return `403 ${d.reason}`;
        }
        await next();
        return `${action} allowed`;
      },
    },
    {
      name: "rate-limit",
      run: async (ctx, next) => {
        const limiter = limiters[rr++ % nodes]!;
        const d = limiter.check(`tenant:${ctx.tenant}`, PLAN_LIMIT[ctx.plan as "free" | "pro"]);
        const h = { "X-RateLimit-Limit": String(d.limit), "X-RateLimit-Remaining": String(d.remaining), "X-Served-By": d.node };
        if (!d.allowed) {
          reply(ctx, 429, { error: "rate limit exceeded", retryAfterSec: d.retryAfterSec }, { ...h, "Retry-After": String(d.retryAfterSec) });
          return `429 on ${d.node}, retry in ${d.retryAfterSec}s`;
        }
        reply(ctx, 200, null, h);
        await next();
        return `${d.remaining} left (${d.node})`;
      },
    },
    {
      name: "cache + handler",
      run: async (ctx) => {
        const q = new URL("http://x" + ctx.path + (ctx.headers["x-query"] ? "?" + ctx.headers["x-query"] : "")).searchParams.get("q") ?? "";
        try {
          const r = await cache.get(`${ctx.tenant}:${q}`, () => loadUpstream(q));
          reply(ctx, 200, r.value, { "X-Cache": r.source });
          return `cache ${r.source}`;
        } catch (e) {
          reply(ctx, 503, { error: (e as Error).message });
          return "503 upstream failed";
        }
      },
    },
  ];
  const handle = compose(chain);

  async function call(method: string, path: string, key?: string, query?: string): Promise<NonNullable<Ctx["res"]> & { trace: Ctx["trace"] }> {
    const ctx: Ctx = { method, path, headers: { "x-api-key": key, "x-query": query }, trace: [] };
    await handle(ctx);
    return { ...(ctx.res ?? { status: 500, body: { error: "no response" }, headers: {} }), trace: ctx.trace };
  }

  return {
    call,
    cache,
    upstream,
    chain,
    setUpstreamDown: (v: boolean) => {
      upstreamDown = v;
    },
  };
}

export type App = ReturnType<typeof createApp>;
