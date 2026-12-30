export interface Rule { key: string; window: number; threshold: number; min_orders: number }
export interface Monitor extends Rule { label: string; changed: boolean }
export interface Alert {
  id: string; monitor: string; merchant: string; name: string; label: string; date: string; age: number;
  value: number; threshold: number; orders: number; status: string; note: string;
}
export interface Summary {
  alerts: number; caught?: number; planted?: number; median_days?: number | null; false_alerts?: number;
}
export interface State {
  source: "sample" | "yours"; merchants: number; days: number; monitors: Monitor[]; alerts: Alert[];
  health: { key: string; alerts: number; reviewed: number; false_alarms: number }[]; score: Summary;
}
export interface Detail { name: string; sector: string; threshold: number; values: (number | null)[]; note: string }
export interface Replay { live: Summary; draft: Summary; newly_alerted: string[]; no_longer: string[] }

export const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
export const shown = (monitor: string, v: number) => (monitor === "volume_jump" ? `${v.toFixed(2)}x usual` : pct(v));

function visitorId() {
  let id = localStorage.getItem("visitor");
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem("visitor", id);
  }
  return id;
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Visitor": visitorId(), "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : `The server answered ${res.status}. Check the numbers.`);
  return json as T;
}
