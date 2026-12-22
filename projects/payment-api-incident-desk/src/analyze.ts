import type { LogEntry } from "./api.ts";
import { FAILING_ID, INSTITUTIONS } from "./institutions.ts";

export interface InstitutionStats {
  id: string;
  name: string;
  requests: number;
  errors: number;
  errorRate: number;
  p95Ms: number;
  doubleDebits: number;
}

export interface Signature {
  institution: string;
  method: string;
  status: number;
  code: string;
  message: string;
  count: number;
  sample: LogEntry;
}

export interface Report {
  requests: number;
  errorRate: number;
  p95Ms: number;
  healthyP95Ms: number;
  doubleDebits: number;
  doubleDebitedCents: number;
  queued: number;
  wallMs: number;
  institutions: InstitutionStats[];
  signatures: Signature[];
  timeline: { second: number; failingP95Ms: number; othersP95Ms: number }[];
}

export function percentile(values: number[], p: number): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1)]!;
}

const rate = (part: number, whole: number) => (whole ? part / whole : 0);
const BUCKET_SECONDS = 5;

export function analyze(log: LogEntry[], debitCount: (paymentId: string) => number, wallMs: number): Report {
  const doubled = new Map<string, LogEntry>();
  for (const e of log) {
    if (e.paymentId && debitCount(e.paymentId) > 1) doubled.set(e.paymentId, e);
  }
  const extraCents = [...doubled.values()].reduce((sum, e) => sum + e.amountCents! * (debitCount(e.paymentId!) - 1), 0);

  const institutions = INSTITUTIONS.map(({ id, name }) => {
    const mine = log.filter((e) => e.institution === id);
    const errors = mine.filter((e) => e.status >= 500).length;
    return {
      id,
      name,
      requests: mine.length,
      errors,
      errorRate: rate(errors, mine.length),
      p95Ms: percentile(mine.map((e) => e.latencyMs), 95),
      doubleDebits: [...doubled.values()].filter((e) => e.institution === id).length,
    };
  });

  const groups = new Map<string, Signature>();
  for (const e of log) {
    const slow = e.spans.some((s) => s.status === "wait" && s.durationMs > 500);
    const twice = e.paymentId !== undefined && doubled.has(e.paymentId);
    if (e.code === "ok" && !slow && !twice) continue;
    if (e.code === "cache_hit") continue;
    const code = twice ? "debited_more_than_once" : e.code === "ok" ? "slow_waiting_for_connection" : e.code;
    const message = twice
      ? "Retried after a timeout; the bank had already taken the money"
      : e.code === "ok"
        ? "Answered, but only after queueing for an outbound connection"
        : e.message;
    const key = `${e.institution} ${e.method} ${code}`;
    const group = groups.get(key);
    if (group) group.count++;
    else groups.set(key, { institution: e.institution, method: e.method, status: e.status, code, message, count: 1, sample: e });
  }

  const buckets = new Map<number, { failing: number[]; others: number[] }>();
  for (const e of log) {
    const second = Math.floor(e.at / 1000 / BUCKET_SECONDS) * BUCKET_SECONDS;
    let bucket = buckets.get(second);
    if (!bucket) buckets.set(second, (bucket = { failing: [], others: [] }));
    (e.institution === FAILING_ID ? bucket.failing : bucket.others).push(e.latencyMs);
  }

  return {
    requests: log.length,
    errorRate: rate(log.filter((e) => e.status >= 500).length, log.length),
    p95Ms: percentile(log.map((e) => e.latencyMs), 95),
    healthyP95Ms: percentile(log.filter((e) => e.institution !== FAILING_ID).map((e) => e.latencyMs), 95),
    doubleDebits: doubled.size,
    doubleDebitedCents: extraCents,
    queued: log.filter((e) => e.code === "queued_circuit_open").length,
    wallMs,
    institutions,
    signatures: [...groups.values()].sort((a, b) => b.count - a.count),
    timeline: [...buckets].map(([second, b]) => ({ second, failingP95Ms: percentile(b.failing, 95), othersP95Ms: percentile(b.others, 95) })),
  };
}
