export type Value = boolean | number | string;
export interface Filter { field: string; op: string; value: Value }
export interface Spec { title: string; filters: Filter[]; sort_by: string; descending: boolean; volume_tb: number }
export interface Example { id: string; listed: boolean; why: string }
export interface Sample { key: string; label: string; need: string; examples: Example[] }
export interface Start { samples: Sample[]; circuits: { id: string; customer: string }[] }
export interface Result {
  rows: Record<string, Value>[];
  total: number;
  columns: string[];
  checks: (Example & { passed: boolean })[];
  ready: boolean;
  blocked_because: string;
  files: Record<string, string>;
}

export const LABELS: Record<string, string> = {
  id: "Circuit", customer: "Customer", segment: "Segment", link_gbps: "Link Gbps", free_gbps: "Free Gbps at peak",
  transfer_hours: "Transfer hours", cloud_latency_ms: "Cloud round trip ms", has_single_point: "One cut isolates it",
  cut_that_isolates: "Conduit at risk", encrypted: "Encrypted",
};
export const OPS: Record<string, string> = { eq: "is", gt: "over", gte: "at least", lt: "under", lte: "at most" };

export function show(value: Value): string {
  return typeof value === "boolean" ? (value ? "yes" : "no") : String(value);
}
