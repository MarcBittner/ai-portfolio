import type { Segment, Store } from "./types";

export const STATE_LABEL: Record<Segment["state"], string> = { up: "Running", fault: "Fault", no_signal: "No signal" };

export const percent = (value: number | null) => (value === null ? "unknown" : `${value}%`);

export const share = (minutes: number, total = 480) => (100 * minutes) / total;

export function totals(stores: Store[]) {
  const sum = (pick: (s: Store) => number) => stores.reduce((n, s) => n + pick(s), 0);
  const up = sum((s) => s.up_minutes);
  const heard = up + sum((s) => s.fault_minutes);
  return {
    uptime: heard ? Math.round((1000 * up) / heard) / 10 : null,
    baskets: sum((s) => s.baskets),
    late: sum((s) => s.late),
    silent: sum((s) => s.silent_minutes),
  };
}
