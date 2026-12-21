export type Token = "demo-alice" | "demo-bob" | "demo-analyst";

export async function api<T>(token: Token, method: string, path: string, body?: unknown, key?: string): Promise<{ status: number; data: T }> {
  const r = await fetch(path, {
    method,
    headers: { authorization: `Bearer ${token}`, "content-type": "application/json", ...(key ? { "idempotency-key": key } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  return { status: r.status, data: (await r.json()) as T };
}

export interface SourceResult { source: string; status: "clear" | "listed" | "failed" | "skipped"; detail: string }
export interface ScanReport { memberId: string; scannedAt: number; results: SourceResult[]; cached: boolean }
export interface Case { id: number; member_id: string; kind: string; masked_value: string; severity: string; score: number; route: string; reasons: string[]; sightings?: number }
export interface Metrics { queued: number; retry: number; done: number; dead: number; cases: number; notified: number }
export interface ScanState { runs: number; peakConcurrency: number; breakers: Record<string, boolean> }
