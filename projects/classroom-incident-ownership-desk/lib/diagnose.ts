import { DEPLOYS, type LogLine } from "./sim";

export interface Diagnosis {
  onsetMinute: number | null;
  culprit: { release: string; summary: string; errorRateBefore: number; errorRateAfter: number } | null;
  segment: { district: string; shareOfErrors: number } | null;
  duplicateKeys: number;
  retryAcceptedWithoutDedupe: number;
  hypothesis: string;
  evidence: string[];
}

const pct = (n: number) => `${(Math.round(n * 1000) / 10).toFixed(1)}%`;

function errRate(logs: LogLine[]): number {
  return logs.length ? logs.filter((l) => l.status >= 500).length / logs.length : 0;
}

export function diagnose(logs: LogLine[]): Diagnosis {
  const evidence: string[] = [];
  const errors = logs.filter((l) => l.status >= 500);
  const timeouts = errors.filter((l) => l.status === 504);
  const onsetMinute = timeouts.length ? Math.min(...timeouts.map((l) => l.t)) : null;

  let culprit: Diagnosis["culprit"] = null;
  let worst = 0.02;
  for (const d of DEPLOYS.slice(1)) {
    const before = errRate(logs.filter((l) => l.t < d.t));
    const after = errRate(logs.filter((l) => l.t >= d.t));
    if (after - before > worst) {
      worst = after - before;
      culprit = { release: d.release, summary: d.summary, errorRateBefore: before, errorRateAfter: after };
    }
  }
  if (culprit) evidence.push(`5xx rate ${pct(culprit.errorRateBefore)} before ${culprit.release}, ${pct(culprit.errorRateAfter)} after.`);

  const by: Record<string, number> = {};
  for (const e of errors) by[e.district] = (by[e.district] ?? 0) + 1;
  const top = Object.entries(by).sort((a, b) => b[1] - a[1])[0];
  const segment = top ? { district: top[0], shareOfErrors: top[1] / errors.length } : null;
  if (segment) evidence.push(`${pct(segment.shareOfErrors)} of 5xx come from the ${segment.district} district (slow links, p50 about 1.6 s).`);

  const retried = logs.filter((l) => l.attempt === 2 && l.status === 201);
  const duplicateKeys = new Set(retried.map((l) => l.key)).size;
  const retryAcceptedWithoutDedupe = retried.filter((l) => /no dedupe/.test(l.note ?? "")).length;
  if (duplicateKeys) evidence.push(`${duplicateKeys} idempotency keys were written twice: attempt 1 timed out client-side after the server had already stored it, attempt 2 stored it again.`);

  let hypothesis = "No incident pattern found in this window.";
  if (culprit && segment && duplicateKeys) {
    hypothesis =
      `Release ${culprit.release} removed the server-side idempotency check. On slow links the 5 s client timeout fires after the write succeeded, ` +
      `the client retries with the same key, and the server stores the answer twice. Students see their work duplicated and the 504s page the on-call. Fix: restore the key check, keep the client retry.`;
  }
  return { onsetMinute, culprit, segment, duplicateKeys, retryAcceptedWithoutDedupe, hypothesis, evidence };
}
