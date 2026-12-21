export interface Order { id: string; carrier: string; destination: string; hsCode: string; valueUsd: number }
export interface Job { id: string; orderId: string; state: "pending" | "done" | "dead"; attempts: number; lastError?: string; bookingRef?: string; hsCode: string }
export interface Attempt { jobId: string; n: number; at: number; outcome: string; detail: string }
export interface TrackingDoc { shipmentId: string; status: string; events: { eventId: string; seq: number; status: string }[] }
export interface State {
  now: number;
  orders: Order[];
  jobs: Job[];
  attempts: Attempt[];
  tracking: TrackingDoc[];
  rollup: { carrier: string; status: string; events: number }[];
  counters: { webhookDuplicates: number; carrierDuplicatesPrevented: number };
}

export const session = Math.random().toString(36).slice(2);

export async function call<T>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "content-type": "application/json", "x-session": session, ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return r.json() as Promise<T>;
}
