export interface Step { kind: "load" | "stop"; at: number; clock: string; order: string; part: boolean }
export interface RouteStep extends Step { van: string; position: number; state: "open" | "done" | "skipped" }
export interface Option {
  key: string; title: string; kept: number; of: number; partial: string[]; moved: string[]; back: string; complete: boolean; sent: boolean;
  vans: Record<string, Step[]>;
}
export interface Order {
  code: string; customer: string; from: string; to: string; van: string; part_ok: boolean; evening: "tonight" | "tomorrow";
  moved_by: string; delivered_at: string | null; late: boolean;
  bags: { what: string; partner: string; place: "partner" | "van" | "customer"; late: boolean }[];
}
export interface Partner { name: string; promised: string; ready: string; late: boolean; bags: number; orders: number }
export interface Night {
  id: string; clock: string; leaves: string; ends: string; applied: string; started: boolean; partners: Partner[]; orders: Order[];
  plan: { number: number; made_at: string; options: Option[]; best: string; changed: string[] } | null;
  steps: RouteStep[]; log: { at: string; who: string; text: string }[]; sample?: string; results?: ScanResult[];
}
export interface ScanResult { id: string; result: "ok" | "conflict" | "repeat" | "refused"; text: string }
export interface QueuedScan { id: string; position: number; at: number; order?: string; orders?: string[] }
export interface Offline { van: string; steps: RouteStep[]; queue: QueuedScan[] }
export interface Action { what: string; body: Record<string, unknown> }

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly changed: string[] = []) { super(message); }
}

export type Send = (path: string, body?: unknown) => Promise<Night>;

export const send: Send = async (path, body) => {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server did not answer. Try again in a few seconds.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new ApiError(data?.detail ?? "Something went wrong on the server. Try again.", res.status, data?.changed);
  return data as Night;
};
