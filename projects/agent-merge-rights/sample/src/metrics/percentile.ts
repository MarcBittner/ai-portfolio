export function percentile(values: number[], percent: number): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((left, right) => left - right);
  const index = Math.ceil((percent / 100) * sorted.length) - 1;
  return sorted[Math.max(0, index)] ?? 0;
}

export function average(values: number[]): number {
  if (values.length === 0) return 0;
  let sum = 0;
  for (const value of values) sum += value;
  return sum / values.length;
}

export function agentsNeeded(callsPerHour: number, averageHandleMs: number, occupancy: number): number {
  const workHours = (callsPerHour * averageHandleMs) / 3_600_000;
  return Math.ceil(workHours / occupancy);
}
