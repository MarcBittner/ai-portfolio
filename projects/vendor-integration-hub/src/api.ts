import { toV1, toV2 } from "./contracts.ts";
import { statusOf, type Check, type Engine } from "./engine.ts";
import type { Limit } from "./kv.ts";
import { KINDS, BackpressureError, type Kind, type Subject } from "./types.ts";
import type { Mode } from "./vendors.ts";

export interface ApiRequest {
  method: string;
  path: string;
  headers: Record<string, string | undefined>;
  body: unknown;
}

export interface ApiResponse {
  status: number;
  headers: Record<string, string>;
  body: unknown;
}

export const API_KEYS: Record<string, { plan: string; limit: Limit }> = {
  "demo-key-free": { plan: "free", limit: { burst: 5, perSecond: 1 } },
  "demo-key-pro": { plan: "pro", limit: { burst: 30, perSecond: 10 } },
};

const IDEM_TTL_MS = 10 * 60_000;

function problem(status: number, title: string, detail: string, headers: Record<string, string> = {}): ApiResponse {
  return { status, headers: { "content-type": "application/problem+json", ...headers }, body: { type: "about:blank", title, status, detail } };
}

function parseSubject(b: unknown): Subject | string {
  const s = (b as { subject?: Partial<Subject> })?.subject;
  if (!s || typeof s.name !== "string" || !s.name.trim() || s.name.length > 120) return "subject.name is required (1-120 characters)";
  if (typeof s.country !== "string" || !/^[A-Z]{2}$/.test(s.country)) return "subject.country must be an ISO 3166 alpha-2 code";
  if (s.type !== "business" && s.type !== "person") return 'subject.type must be "business" or "person"';
  return { name: s.name.trim(), country: s.country, type: s.type };
}

function render(c: Check, version: 1 | 2) {
  const results: Record<string, unknown> = {};
  for (const k of c.kinds) {
    const v = c.results[k];
    if (v) results[k] = version === 1 ? toV1(v) : toV2(v);
  }
  const base = { id: c.id, status: statusOf(c), subject: c.subject, results, failed: c.failed };
  return version === 1 ? base : { ...base, kinds: c.kinds, createdAt: new Date(c.createdAt).toISOString(), links: { self: `/api/v2/checks/${c.id}` } };
}

export function handle(engine: Engine, req: ApiRequest): ApiResponse {
  const m = /^\/api\/v([12])\/(.*)$/.exec(req.path);
  if (!m) return problem(404, "Not found", `no route ${req.path}`);
  const version = Number(m[1]) as 1 | 2;
  const rest = m[2]!;
  const vh: Record<string, string> = version === 1 ? { deprecation: "true", link: '</api/v2/checks>; rel="successor-version"' } : {};

  if (req.method === "GET" && rest === "state") return { status: 200, headers: vh, body: state(engine) };

  const auth = /^Bearer (.+)$/.exec(req.headers["authorization"] ?? "")?.[1];
  const key = auth ? API_KEYS[auth] : undefined;
  if (!key || !auth) return problem(401, "Unauthorized", "send Authorization: Bearer <key>; try demo-key-free or demo-key-pro", { "www-authenticate": "Bearer" });

  const lim = engine.limiter.take(auth, key.limit);
  const rl = { "ratelimit-limit": String(lim.limit), "ratelimit-remaining": String(lim.remaining) };
  if (!lim.allowed) return problem(429, "Too Many Requests", `plan ${key.plan} allows ${key.limit.perSecond} request/s after a burst of ${key.limit.burst}`, { ...rl, ...vh, "retry-after": String(Math.max(1, Math.ceil(lim.retryAfterMs / 1000))) });
  const h = { ...rl, ...vh };

  if (req.method === "POST" && rest === "checks") {
    const subject = parseSubject(req.body);
    if (typeof subject === "string") return problem(400, "Invalid request", subject, h);
    const asked = (req.body as { kinds?: unknown }).kinds;
    const kinds = (Array.isArray(asked) ? asked : KINDS) as Kind[];
    if (!kinds.length || kinds.some((k) => !KINDS.includes(k))) return problem(400, "Invalid request", `kinds must be a non-empty subset of ${KINDS.join(", ")}`, h);
    const idem = req.headers["idempotency-key"];
    const idemKey = idem ? `idem:${auth}:${idem}` : undefined;
    if (idemKey) {
      const prior = engine.kv.get<string>(idemKey);
      const c = prior ? engine.checks.get(prior) : undefined;
      if (c) return { status: 200, headers: { ...h, "idempotent-replay": "true" }, body: render(c, version) };
    }
    try {
      const c = engine.create(subject, [...new Set(kinds)]);
      if (idemKey) engine.kv.set(idemKey, c.id, IDEM_TTL_MS);
      return { status: 202, headers: { ...h, location: `/api/v${version}/checks/${c.id}` }, body: render(c, version) };
    } catch (e) {
      if (e instanceof BackpressureError) return problem(503, "Event bus saturated", e.message, { ...h, "retry-after": String(Math.ceil(e.retryAfterMs / 1000)) });
      throw e;
    }
  }

  const one = /^checks\/([\w]+)$/.exec(rest);
  if (req.method === "GET" && one) {
    const c = engine.checks.get(one[1]!);
    return c ? { status: 200, headers: h, body: render(c, version) } : problem(404, "Not found", `no check ${one[1]}`, h);
  }
  if (req.method === "POST" && rest === "demo/burst") {
    const n = Math.min(200, Math.max(1, Number((req.body as { n?: number })?.n ?? 30)));
    let accepted = 0;
    let rejected = 0;
    for (let i = 0; i < n; i++) {
      try {
        engine.create({ name: `Burst Co ${i}`, country: "US", type: "business" }, ["kyb", "aml"]);
        accepted++;
      } catch (e) {
        if (!(e instanceof BackpressureError)) throw e;
        rejected++;
      }
    }
    return { status: 200, headers: h, body: { requested: n, accepted, rejectedWithBackpressure: rejected } };
  }
  const chaos = /^vendors\/([\w-]+)\/mode$/.exec(rest);
  if (req.method === "PUT" && chaos) {
    const b = req.body as { mode?: Mode; failRate?: number };
    if (!["ok", "flaky", "down"].includes(b?.mode ?? "")) return problem(400, "Invalid request", 'mode must be "ok", "flaky" or "down"', h);
    try {
      return { status: 200, headers: h, body: engine.fleet.setMode(chaos[1]!, b.mode!, b.failRate ?? 0.6) };
    } catch {
      return problem(404, "Not found", `no vendor ${chaos[1]}`, h);
    }
  }
  const rep = /^dead-letters\/([\w]+)\/replay$/.exec(rest);
  if (req.method === "POST" && rep) return engine.replay(rep[1]!) ? { status: 202, headers: h, body: { replayed: rep[1] } } : problem(404, "Not found", `no dead letter ${rep[1]}`, h);
  return problem(404, "Not found", `no route ${req.method} ${req.path}`, h);
}

export function state(engine: Engine) {
  const recent = [...engine.checks.values()].slice(-8).reverse().map((c) => ({ id: c.id, name: c.subject.name, status: statusOf(c), done: Object.keys(c.results).length, failed: Object.keys(c.failed).length, of: c.kinds.length }));
  return {
    bus: { lag: engine.bus.lag, highWatermark: engine.bus.highWatermark, partitions: engine.bus.partitions },
    vendors: [...engine.fleet.state.values()].map((v) => ({ ...v, breaker: engine.breakers.get(v.id)!.state, inFlight: engine.bulkheads.get(v.id)!.inFlight })),
    deadLetters: engine.bus.dlq.map((d) => ({ id: d.id, key: d.rec.key, subject: d.rec.value.subject.name, kind: d.rec.value.kind, error: d.error, permanent: d.permanent })),
    events: engine.bus.events.slice(-40).reverse().map((e) => ({ ...e, time: new Date(e.t).toISOString().slice(11, 23) })),
    recent,
  };
}

export const OPENAPI = {
  openapi: "3.1.0",
  info: { title: "Verification API", version: "2.0.0", description: "v1 is frozen and deprecated; v2 adds band and evidence. Both are served from one internal contract." },
  servers: [{ url: "/" }],
  paths: {
    "/api/v2/checks": { post: { summary: "Start a check; 202 with a Location header. Idempotency-Key supported.", security: [{ bearer: [] }] } },
    "/api/v2/checks/{id}": { get: { summary: "Read a check and its per-vendor results" } },
    "/api/v1/checks": { post: { summary: "Same, frozen v1 contract (Deprecation header set)", deprecated: true } },
    "/api/v1/dead-letters/{id}/replay": { post: { summary: "Replay a dead-lettered job" } },
  },
  components: { securitySchemes: { bearer: { type: "http", scheme: "bearer" } } },
};
