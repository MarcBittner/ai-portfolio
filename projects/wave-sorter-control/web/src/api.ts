const session = (() => {
  const key = "wave-session";
  let id = localStorage.getItem(key);
  if (!id) {
    id = Math.random().toString(36).slice(2);
    localStorage.setItem(key, id);
  }
  return id;
})();

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const reply = await fetch(`/api/${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-session": session, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `The server did not answer (${reply.status}). Try again.`);
  }
  return data as T;
}

export type Wave = {
  id: string; cutoff: string; total: number; left: number; by_carrier: Record<string, number>;
  finish: string; margin_min: number; status: string; done: boolean;
};
export type Lane = {
  id: string; carrier: string | null; flex: boolean; rate: number; queued: number; buffer: number;
  packed: number; down_min: number;
};
export type Advice = { label: string; action: "policy" | "flex"; value: string; saves_min: number };
export type Event = { seq: number; topic: string; service: string; clock: string; data: Record<string, unknown> };
export type Floor = {
  clock: string; waves: Wave[]; lanes: Lane[]; policy: string; flex: string | null; recirculated: number;
  on_belt: number; done: boolean; advice: Advice[]; events: Event[];
};
export type Score = {
  train_shifts: number; test_shifts: number; test_predictions: number;
  model_error_min: number; rate_math_error_min: number;
};
