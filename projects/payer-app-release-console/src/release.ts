export interface Version { id: string; note: string; errorRate: (pct: number) => number; p95: (pct: number) => number }

export const VERSIONS: Version[] = [
  { id: "v1.4.0", note: "Audit queue with duplicate and unit-limit rules", errorRate: () => 0.2, p95: (p) => 210 + p },
  { id: "v1.5.0", note: "Adds level-vs-time rule (reads encounter minutes per claim)", errorRate: (p) => (p >= 25 ? 4.6 : 0.3), p95: (p) => (p >= 25 ? 910 : 230 + p) },
  { id: "v1.5.1", note: "v1.5.0 with the encounter read batched", errorRate: () => 0.3, p95: (p) => 240 + p },
];

export const SLO = { maxErrorRate: 1.0, maxP95: 400 };
export const STEPS = [5, 25, 100];

export interface Point { pct: number; errorRate: number; p95: number; ok: boolean }
export type Status = "healthy" | "halted" | "rolled-back" | "in-progress";

export interface Deploy {
  version: string; live: string; previous: string; points: Point[]; status: Status; log: string[];
}

export class Release {
  live = "v1.4.0";
  history: Deploy[] = [];
  current?: Deploy;

  start(versionId: string): Deploy {
    const v = VERSIONS.find((x) => x.id === versionId);
    if (!v) throw new Error("unknown version");
    if (versionId === this.live) throw new Error("already live");
    if (this.current && this.current.status === "in-progress") throw new Error("a deploy is in progress");
    this.current = { version: v.id, live: this.live, previous: this.live, points: [], status: "in-progress", log: [`deploy ${v.id} started from ${this.live}`] };
    return this.current;
  }

  advance(): Deploy {
    const d = this.current;
    if (!d || d.status !== "in-progress") throw new Error("no deploy in progress");
    const v = VERSIONS.find((x) => x.id === d.version)!;
    const pct = STEPS[d.points.length];
    const errorRate = v.errorRate(pct), p95 = v.p95(pct);
    const ok = errorRate <= SLO.maxErrorRate && p95 <= SLO.maxP95;
    d.points.push({ pct, errorRate, p95, ok });
    d.log.push(`${pct}% traffic: errors ${errorRate}%, p95 ${p95}ms, ${ok ? "within SLO" : "SLO breached, rollout halted"}`);
    if (!ok) d.status = "halted";
    else if (pct === 100) { d.status = "healthy"; this.live = d.version; d.live = d.version; d.log.push(`${d.version} is live`); this.history.push(d); }
    return d;
  }

  rollback(): Deploy {
    const d = this.current;
    if (!d || d.status !== "halted") throw new Error("nothing to roll back");
    d.status = "rolled-back";
    d.log.push(`rolled back to ${d.previous}; traffic 100% on ${d.previous}`);
    this.history.push(d);
    return d;
  }
}
