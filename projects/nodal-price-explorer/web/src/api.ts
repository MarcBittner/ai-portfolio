export type Zone = "North" | "West" | "Coast" | "South";
export interface Parts { lmp: number; energy: number; congestion: number; loss: number }
export interface NodePrice extends Parts {
  code: string; kind: "hub" | "gen" | "load"; zone: Zone; x: number; y: number;
  day_ahead: number; gap: number; stale: boolean;
}
export interface Timing { query_ms: number; rows_read: number }
export interface Market { at: string; nodes: NodePrice[]; rejected: number; timing: Timing }
export interface Point extends Parts { ts: string; day_ahead: number }
export interface Series { code: string; zone: Zone; bucket_minutes: number; points: Point[]; timing: Timing }
export interface Break {
  code: string; zone: Zone; ts: string; real_time: number; day_ahead: number; gap: number; driver: string;
}
export interface Rejected { ts: string; node_code: string; reason: string }
export interface Published { at: string; accepted: number; rejected: Rejected[] }

export async function call<T>(path: string, method = "GET"): Promise<T> {
  const res = await fetch(path, { method });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `request failed (${res.status})`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}
