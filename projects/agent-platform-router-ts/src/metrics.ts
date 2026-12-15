import type { RouteResult } from "./types.ts";

export class Metrics {
  private recent: RouteResult[] = [];
  private seq = 0;
  total = 0;
  blocked = 0;
  failedAttempts = 0;
  fallbacks = 0;
  costUsd = 0;
  private byModel = new Map<string, { calls: number; costUsd: number; ms: number }>();
  private latencies: number[] = [];

  nextId(): number {
    return ++this.seq;
  }

  record(r: RouteResult): void {
    this.total++;
    if (r.blocked) this.blocked++;
    this.failedAttempts += r.attempts.filter((a) => !a.ok).length;
    if (r.ok && r.attempts.length > 1) this.fallbacks++;
    this.costUsd += r.costUsd;
    if (r.ok && r.model) {
      const cur = this.byModel.get(r.model) ?? { calls: 0, costUsd: 0, ms: 0 };
      cur.calls++;
      cur.costUsd += r.costUsd;
      cur.ms += r.ms;
      this.byModel.set(r.model, cur);
      this.latencies.push(r.ms);
      if (this.latencies.length > 500) this.latencies.shift();
    }
    this.recent.unshift(r);
    if (this.recent.length > 50) this.recent.pop();
  }

  percentile(p: number): number {
    if (this.latencies.length === 0) return 0;
    const s = [...this.latencies].sort((a, b) => a - b);
    return s[Math.min(s.length - 1, Math.floor((p / 100) * s.length))] ?? 0;
  }

  snapshot() {
    return {
      requests: this.total,
      blocked: this.blocked,
      failedAttempts: this.failedAttempts,
      fallbacks: this.fallbacks,
      costUsd: Number(this.costUsd.toFixed(6)),
      p50Ms: this.percentile(50),
      p95Ms: this.percentile(95),
      byModel: Object.fromEntries(
        [...this.byModel].map(([k, v]) => [
          k,
          { calls: v.calls, costUsd: Number(v.costUsd.toFixed(6)), avgMs: Math.round(v.ms / v.calls) },
        ]),
      ),
      recent: this.recent.slice(0, 20),
    };
  }

  prometheus(): string {
    const s = this.snapshot();
    const lines = [
      "# TYPE apr_requests_total counter",
      `apr_requests_total ${s.requests}`,
      "# TYPE apr_blocked_total counter",
      `apr_blocked_total ${s.blocked}`,
      "# TYPE apr_failed_attempts_total counter",
      `apr_failed_attempts_total ${s.failedAttempts}`,
      "# TYPE apr_fallbacks_total counter",
      `apr_fallbacks_total ${s.fallbacks}`,
      "# TYPE apr_cost_usd_total counter",
      `apr_cost_usd_total ${s.costUsd}`,
      "# TYPE apr_latency_ms summary",
      `apr_latency_ms{quantile="0.5"} ${s.p50Ms}`,
      `apr_latency_ms{quantile="0.95"} ${s.p95Ms}`,
    ];
    for (const [m, v] of Object.entries(s.byModel)) {
      lines.push(`apr_model_calls_total{model="${m}"} ${v.calls}`);
      lines.push(`apr_model_cost_usd_total{model="${m}"} ${v.costUsd}`);
    }
    return lines.join("\n") + "\n";
  }
}
