import { CircuitBreaker } from "./breaker.ts";
import { INSTITUTIONS, type SimulatedInstitutions } from "./institutions.ts";
import { ConnectionPool } from "./pool.ts";

export interface Fixes {
  idempotency: boolean;
  breaker: boolean;
  cache: boolean;
}

export const NO_FIXES: Fixes = { idempotency: false, breaker: false, cache: false };

export interface ApiRequest {
  id: string;
  method: "GET" | "POST";
  institution: string;
  accountId: string;
  amountCents?: number;
  idempotencyKey?: string;
}

export interface Span {
  label: string;
  startMs: number;
  durationMs: number;
  status: "ok" | "error" | "wait";
}

export interface LogEntry {
  id: string;
  at: number;
  method: "GET" | "POST";
  path: string;
  institution: string;
  status: number;
  latencyMs: number;
  code: string;
  message: string;
  paymentId?: string;
  amountCents?: number;
  spans: Span[];
}

const ATTEMPTS = 3;
const CACHE_TTL_MS = 60_000;
const POOL_SIZE = 64;
const MAX_WAIT_MS = 3000;
export const MAX_REMEMBERED = 50_000;

export function isInstitution(id: unknown): id is string {
  return INSTITUTIONS.some((i) => i.id === id);
}

function remember<V>(map: Map<string, V>, key: string, value: V): void {
  if (map.size >= MAX_REMEMBERED) map.delete(map.keys().next().value!);
  map.set(key, value);
}

export class LiabilityApi {
  private pool = new ConnectionPool(POOL_SIZE);
  private breakers = new Map(INSTITUTIONS.map((i) => [i.id, new CircuitBreaker()]));
  private cache = new Map<string, number>();
  private payments = new Map<string, LogEntry>();
  private upstream: SimulatedInstitutions;
  fixes: Fixes;

  constructor(upstream: SimulatedInstitutions, fixes: Fixes = NO_FIXES) {
    this.upstream = upstream;
    this.fixes = fixes;
  }

  handle(req: ApiRequest, at: number): LogEntry {
    const write = req.method === "POST";
    const path = write ? "/v1/payments" : `/v1/accounts/${req.accountId}/liabilities`;
    const spans: Span[] = [];
    let clock = at;
    const done = (status: number, code: string, message: string, paymentId?: string): LogEntry => ({
      id: req.id,
      at,
      method: req.method,
      path,
      institution: req.institution,
      status,
      latencyMs: Math.round(clock - at) + 4,
      code,
      message,
      paymentId,
      amountCents: req.amountCents,
      spans,
    });

    if (write) {
      const first = this.payments.get(req.idempotencyKey!);
      if (first) return { ...first, id: req.id, at, latencyMs: 4, code: "idempotent_replay", spans: [] };
    } else if (this.fixes.cache) {
      const cachedAt = this.cache.get(req.accountId);
      if (cachedAt !== undefined && at - cachedAt < CACHE_TTL_MS) return done(200, "cache_hit", "Served from cache");
    }

    const paymentId = write ? `pmt_${req.idempotencyKey}` : undefined;
    const breaker = this.breakers.get(req.institution)!;
    let result: LogEntry | undefined;
    for (let attempt = 1; attempt <= ATTEMPTS && !result; attempt++) {
      if (this.fixes.breaker && breaker.isOpen(clock)) {
        if (write) result = done(202, "queued_circuit_open", "Institution is failing: payment held, not sent", paymentId);
        else if (this.cache.has(req.accountId)) result = done(200, "stale_cache", "Institution is failing: last known balances");
        else result = done(503, "institution_unavailable", "Institution is failing: refused at once");
        break;
      }
      if (this.pool.earliestStart(clock) - clock > MAX_WAIT_MS) {
        spans.push({ label: "Gave up waiting for a free connection", startMs: clock - at, durationMs: MAX_WAIT_MS, status: "wait" });
        clock += MAX_WAIT_MS;
        result = done(503, "no_free_connection", "Every outbound connection was busy", paymentId);
        break;
      }
      const reply = this.upstream.call(
        req.institution,
        write ? { paymentId: paymentId!, key: this.fixes.idempotency ? req.idempotencyKey : undefined } : null,
      );
      const start = this.pool.reserve(clock, reply.durationMs);
      if (start > clock) spans.push({ label: "Waiting for a free connection", startMs: clock - at, durationMs: Math.round(start - clock), status: "wait" });
      clock = start + reply.durationMs;
      breaker.report(clock, reply.outcome === "ok");
      const sent = write ? (reply.debited ? ", bank debited the account" : ", no new debit") : "";
      spans.push({
        label: `Attempt ${attempt}: ${reply.outcome === "ok" ? "reply received" : "timed out"}${sent}`,
        startMs: Math.round(start - at),
        durationMs: reply.durationMs,
        status: reply.outcome === "ok" ? "ok" : "error",
      });
      if (reply.outcome === "ok") {
        if (!write) remember(this.cache, req.accountId, clock);
        result = done(write ? 201 : 200, attempt > 1 ? "ok_after_retry" : "ok", attempt > 1 ? `Succeeded on attempt ${attempt}` : "OK", paymentId);
      }
    }
    result ??= done(504, "upstream_timeout", `No reply after ${ATTEMPTS} attempts`, paymentId);
    if (write) remember(this.payments, req.idempotencyKey!, result);
    return result;
  }
}
