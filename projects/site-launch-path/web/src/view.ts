import type { Summary, Task, Update } from "./types";

export function slip(days: number): string {
  if (days === 0) return "on the target date";
  const n = Math.abs(days);
  return `${n} day${n === 1 ? "" : "s"} ${days > 0 ? "late" : "early"}`;
}

export function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function counts(sites: Summary[]) {
  return {
    late: sites.filter((s) => s.days_late > 0).length,
    blocked: sites.filter((s) => s.holding?.blocked).length,
  };
}

export function state(t: Task): string {
  if (t.done) return t.overridden ? "done by override" : "done";
  if (t.blocked) return `blocked: ${t.blocked}`;
  if (t.expected) return `expected ${t.expected}`;
  return t.waiting_on.length ? "not started" : "ready";
}

export function update(site: string, task: Task, status: Update["status"], expected: string, stamp: number): Update {
  return {
    event_id: `${site}-${task.key}-${stamp}`,
    site,
    task: task.key,
    status,
    sequence: task.sequence + 1,
    ...(status === "delayed" ? { expected } : {}),
  };
}
