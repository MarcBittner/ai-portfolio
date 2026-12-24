import type { Finding, Phase, Pod, Second } from "./types";

export const CAUSES: Record<string, string> = {
  short: "for lack of pods",
  cold: "sent to pods that are still cold",
  booting: "sent to pods that do not listen yet",
  shutdown: "sent to pods that stopped listening",
  cut: "killed half way",
  nobody: "with no pod in the endpoints",
  errors: "answered wrongly by the new version",
};

const FIELDS: Record<string, string> = {
  pull_s: "Schedule and pull", boot_s: "Boot until it listens", warm_s: "Warm-up", cold_percent: "Capacity when cold",
  rps_per_pod: "Requests/s one warm pod serves", slow_percent: "Long requests", slow_s: "Longest request",
  propagation_s: "Endpoint update takes", db_pool: "Pool per pod", db_other: "Connections of others", db_max: "Usable connections",
  accept_failed: "Failed requests you accept", traffic: "Requests/s by hour", warm_path: "Path that waits for the warm-up",
  error_percent: "Answers that are wrong", threshold_percent: "Alert at error rate", window_s: "Measured over",
  rollback_takes_s: "Rollback takes", live: "Running now", proposed: "This change",
};

/** The server names a field by its key. The reader knows it by its label. */
export function readable(message: string): string {
  const found = /^(?:(?:facts|release) )?(\w+)(?: \d+)?: (?:Input|String) should (.+)$/.exec(message);
  return found && FIELDS[found[1]] ? `${FIELDS[found[1]]}: this should ${found[2]}.` : message;
}

export const clock = (hour: number) => `${String(hour).padStart(2, "0")}:00`;
export const count = (n: number) => Math.round(n).toLocaleString("en-US");
export const failing = (second: Second) => Object.values(second.lost).reduce((a, b) => a + b, 0);

export interface Segment {
  phase: Phase;
  from: number;
  to: number;
}

export function segments(pod: Pod, start: number): Segment[] {
  return pod.spans
    .map((span, i) => ({
      phase: span.phase,
      from: Math.max(start, span.from),
      to: pod.spans[i + 1]?.from ?? pod.to,
    }))
    .filter((s) => s.to > s.from);
}

const DEAF: Phase[] = ["starting", "booting", "crashed"];

/** When the endpoints still send requests to a pod that has nobody listening. */
export function deafTime(pod: Pod, start: number, end: number): { from: number; to: number }[] {
  if (pod.routed === null) return [];
  const until = pod.left ?? end;
  const out = segments(pod, start)
    .filter((s) => DEAF.includes(s.phase))
    .map((s) => ({ from: Math.max(s.from, pod.routed!), to: Math.min(s.to, until) }));
  if (pod.sigterm !== null && pod.left !== null) {
    out.push({ from: Math.max(pod.sigterm, pod.routed), to: Math.min(pod.left, end) });
  }
  return out.filter((s) => s.to > s.from);
}

export function phaseAt(pod: Pod, t: number): Phase | null {
  if (t >= pod.to) return null;
  return pod.spans.filter((s) => s.from <= t).at(-1)?.phase ?? null;
}

export function effect(finding: Finding): string {
  if (finding.saves) return `Alone it saves ${count(finding.saves)} requests at this hour.`;
  if (finding.saves_next) return `It saves ${count(finding.saves_next)} requests from the next deploy on, not in this one.`;
  if (finding.blocker) return "The deploy cannot be called safe without it.";
  if (finding.helps === "next") return "It protects the pods that this deploy starts, once they are replaced.";
  return "Alone it changes nothing at this hour. It matters at a busier one, or once a bigger problem is gone.";
}

/** Round axis steps, at most `most` of them. */
export function ticks(max: number, most: number): number[] {
  if (max <= 0) return [0];
  const raw = max / most;
  const size = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * size).find((s) => s >= raw)!;
  return Array.from({ length: Math.floor(max / step + 1e-9) + 1 }, (_, i) => i * step);
}
