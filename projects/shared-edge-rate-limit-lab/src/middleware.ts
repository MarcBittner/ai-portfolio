import { authenticate, PLANS, type Principal, type Scope } from "./auth.ts";
import type { GlobalLimiter } from "./limiter.ts";

export interface Ctx {
  now: number;
  path: string;
  method: string;
  apiKey?: string;
  need: Scope;
  principal?: Principal;
  notes: string[];
}
export interface Res {
  status: number;
  body: unknown;
}
export type Handler = (c: Ctx) => Promise<Res>;
export type Middleware = (next: Handler) => Handler;

export const compose =
  (...mw: Middleware[]) =>
  (final: Handler): Handler =>
    mw.reduceRight((next, m) => m(next), final);

export const withAuth: Middleware = (next) => async (c) => {
  const r = authenticate(c.apiKey, c.need);
  if (!r.ok) return { status: r.status, body: { error: r.why } };
  c.principal = r.principal;
  c.notes.push(`auth: tenant ${r.principal.tenant}`);
  return next(c);
};

export const withRateLimit =
  (limiter: GlobalLimiter): Middleware =>
  (next) =>
  async (c) => {
    const t = c.principal!.tenant;
    const d = limiter.check(t, PLANS[t] ?? { ratePerSec: 1, burst: 2 }, c.now);
    c.notes.push(`limit: ${d.reason}, ${d.remaining} left`);
    if (!d.allowed) return { status: d.reason === "limited" ? 429 : 503, body: { error: d.reason } };
    return next(c);
  };

export const withNotes: Middleware = (next) => async (c) => {
  const r = await next(c);
  return { status: r.status, body: { result: r.body, trace: c.notes } };
};
