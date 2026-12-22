export interface Marker { marker: string; value: number; unit: string; level: string; lab: number[]; clinic: number[] }
export interface Result {
  id: number; message_id: string; lab: string; panel: string; mrn: string; dob: string; patient: string | null;
  status: string; level: string; waited_hours: number; markers: Marker[]; signed_by: string | null;
  message: string | null; told_by: string | null;
}
export interface Stats {
  target_hours: number; goal_percent: number; within_percent: number; median_hours: number; told: number;
  open: number; late_open: number; to_sign_off: number; to_tell: number;
}
export interface Board {
  stats: Stats; queue: Result[]; staff: string[];
  ranges: { marker: string; unit: string; clinic_low: number; clinic_high: number }[];
  patients: { id: number; mrn: string; name: string; dob: string }[];
  log: { at: string; who: string; action: string; message_id: string }[];
}
export interface Draft { text: string; source: string; checked: string; sent_to_model: string }

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const r = await fetch(`/api/${path}`, {
    method,
    headers: body === undefined ? undefined : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${r.status})`);
  return data as T;
}
