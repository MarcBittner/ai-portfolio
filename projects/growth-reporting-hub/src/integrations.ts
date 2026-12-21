export type Kind = "AD_NETWORK" | "ATTRIBUTION" | "APP_STORE";
export interface Connector { id: string; name: string; kind: Kind; pulls: string; expectedRows: number }
export interface Run { id: string; connectorId: string; startedAt: string; status: "SUCCESS" | "PARTIAL" | "FAILED"; attempts: number; backoffMs: number[]; rowsPulled: number; expectedRows: number; durationMs: number; error: string | null }

export const connectors: Connector[] = [
  { id: "n1", name: "Social ad network", kind: "AD_NETWORK", pulls: "daily spend, impressions, clicks by campaign", expectedRows: 120 },
  { id: "n2", name: "Programmatic network", kind: "AD_NETWORK", pulls: "daily spend and installs by placement", expectedRows: 80 },
  { id: "t1", name: "Attribution partner", kind: "ATTRIBUTION", pulls: "installs, trials, paid subscriptions by source", expectedRows: 200 },
  { id: "s1", name: "iOS app store reports", kind: "APP_STORE", pulls: "downloads and proceeds by country", expectedRows: 60 },
  { id: "s2", name: "Android app store reports", kind: "APP_STORE", pulls: "installs, ratings and revenue by country", expectedRows: 60 },
];

export const MAX_ATTEMPTS = 4;
const BASE_BACKOFF_MS = 1000;
const NOW = Date.parse("2026-12-14T09:00:00Z");

type Outcome = { kind: "ok"; rows: number } | { kind: "rate_limited" } | { kind: "auth" } | { kind: "short"; rows: number };

function script(c: Connector, runNo: number): Outcome[] {
  if (c.id === "t1" && runNo % 4 === 1) return [{ kind: "rate_limited" }, { kind: "rate_limited" }, { kind: "ok", rows: c.expectedRows }];
  if (c.id === "s1" && runNo >= 12) return [{ kind: "auth" }];
  if (c.id === "n2" && runNo % 5 === 2) return [{ kind: "short", rows: Math.round(c.expectedRows * 0.7) }];
  return [{ kind: "ok", rows: c.expectedRows + ((runNo * 7) % 9) - 4 }];
}

export function execute(c: Connector, runNo: number, startedAt: string, id: string): Run {
  const steps = script(c, runNo);
  const backoffMs: number[] = [];
  let attempts = 0;
  let status: Run["status"] = "FAILED", rowsPulled = 0, error: string | null = null;
  for (const s of steps) {
    attempts++;
    if (s.kind === "rate_limited") {
      if (attempts >= MAX_ATTEMPTS) { error = "rate limited, retries exhausted"; break; }
      backoffMs.push(BASE_BACKOFF_MS * 2 ** (attempts - 1));
      continue;
    }
    if (s.kind === "auth") { error = "401 credentials expired (not retried)"; break; }
    rowsPulled = s.rows;
    status = s.kind === "short" || s.rows < c.expectedRows * 0.9 ? "PARTIAL" : "SUCCESS";
    if (status === "PARTIAL") error = `pulled ${s.rows} of about ${c.expectedRows} rows`;
  }
  return { id, connectorId: c.id, startedAt, status, attempts, backoffMs, rowsPulled, expectedRows: c.expectedRows, durationMs: 400 + attempts * 350 + backoffMs.reduce((a, b) => a + b, 0), error };
}

export const runs: Run[] = [];
const counts = new Map<string, number>();

function record(c: Connector, startedAt: string) {
  const n = (counts.get(c.id) ?? 0) + 1;
  counts.set(c.id, n);
  const run = execute(c, n, startedAt, `r${runs.length + 1}`);
  runs.push(run);
  return run;
}

for (let d = 13; d >= 0; d--) for (const c of connectors) record(c, new Date(NOW - d * 86400000).toISOString());

export function runNow(connectorId: string) {
  const c = connectors.find((x) => x.id === connectorId);
  if (!c) throw new Error("unknown connector");
  if (runs.length > 400) runs.splice(0, 100);
  return record(c, new Date().toISOString());
}

export function monitor() {
  return connectors.map((c) => {
    const mine = runs.filter((r) => r.connectorId === c.id);
    const recent = mine.slice(-7);
    const lastOk = [...mine].reverse().find((r) => r.status === "SUCCESS");
    const last = mine[mine.length - 1];
    const successRate = Math.round((recent.filter((r) => r.status === "SUCCESS").length / recent.length) * 100);
    const state = last.status === "FAILED" ? "FAILING" : successRate < 80 ? "DEGRADED" : "HEALTHY";
    return { ...c, state, successRate, lastSuccessAt: lastOk?.startedAt ?? null, lastRun: last, alert: state === "HEALTHY" ? null : last.error ?? `success rate ${successRate}% over the last 7 runs` };
  });
}
