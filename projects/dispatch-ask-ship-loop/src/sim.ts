import { Bus } from "./bus";
import { makeDrivers, makeJobs } from "./data";
import { Assignment, Driver, Job, Metrics } from "./types";

export type Policy = "manual-sweep" | "auto-nearest";
export const SWEEP_MIN = 12;
const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
const serviceMin = (miles: number) => 15 + Math.ceil(miles / 2);

export function percentile(sorted: number[], p: number): number {
  if (!sorted.length) return 0;
  return sorted[Math.max(0, Math.ceil((p / 100) * sorted.length) - 1)];
}

export interface SimResult { policy: Policy; assignments: Assignment[]; unassigned: string[]; bus: Bus }

export function simulate(policy: Policy, jobs: Job[] = makeJobs(), drivers: Driver[] = makeDrivers(), horizonPad = 240): SimResult {
  const bus = new Bus();
  const free = new Map(drivers.map((d) => [d.id, { ...d, freeAt: 0 }]));
  const pending: Job[] = [];
  const assignments: Assignment[] = [];
  const byJob = new Map(jobs.map((j) => [j.id, j]));
  let now = 0;

  bus.subscribe("jobs.created", (m) => pending.push(byJob.get(m.id)!));
  bus.subscribe("jobs.assigned", (m) => {
    assignments.push({ jobId: m.id, driverId: String(m.data.driverId), waitMin: now - byJob.get(m.id)!.minute, deadheadMi: Number(m.data.deadheadMi) });
  });

  const horizon = jobs[jobs.length - 1].minute + horizonPad;
  const arrivals = [...jobs];
  for (now = 0; now <= horizon; now++) {
    while (arrivals.length && arrivals[0].minute <= now) { const j = arrivals.shift()!; bus.publish("jobs.created", j.id, { equipment: j.equipment }); }
    if (policy === "manual-sweep" && now % SWEEP_MIN !== 0) continue;
    for (let i = 0; i < pending.length; ) {
      const job = pending[i];
      const idle = [...free.values()].filter((d) => d.freeAt <= now && d.equipment === job.equipment);
      if (!idle.length) { i++; continue; }
      const pick = policy === "auto-nearest" ? idle.sort((a, b) => dist(a, job) - dist(b, job) || a.id.localeCompare(b.id))[0] : idle.sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }))[0];
      const miles = dist(pick, job);
      pick.freeAt = now + serviceMin(miles); pick.x = job.x; pick.y = job.y;
      pending.splice(i, 1);
      bus.publish("jobs.assigned", job.id, { driverId: pick.id, deadheadMi: miles });
      bus.publish("jobs.assigned", job.id, { driverId: pick.id, deadheadMi: miles });
    }
  }
  return { policy, assignments, unassigned: pending.map((j) => j.id), bus };
}

export function metrics(r: SimResult, equipment: Job["equipment"] | "all", jobs: Job[] = makeJobs()): Metrics {
  const ids = new Set(jobs.filter((j) => equipment === "all" || j.equipment === equipment).map((j) => j.id));
  const a = r.assignments.filter((x) => ids.has(x.jobId));
  const waits = a.map((x) => x.waitMin).sort((p, q) => p - q);
  return {
    n: ids.size, assigned: a.length, unassigned: ids.size - a.length,
    p50: percentile(waits, 50), p90: percentile(waits, 90),
    deadheadMi: a.reduce((s, x) => s + x.deadheadMi, 0),
  };
}
