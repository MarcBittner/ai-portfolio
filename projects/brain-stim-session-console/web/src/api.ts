const KEY = "stim-workspace";

export async function workspace(): Promise<string> {
  const saved = localStorage.getItem(KEY);
  if (saved && (await fetch("/api/patients", { headers: { "X-Workspace": saved } })).ok) return saved;
  const response = await fetch("/api/workspace", { method: "POST" });
  if (!response.ok) throw new Error("Could not open a workspace. Reload the page.");
  const { id } = await response.json();
  localStorage.setItem(KEY, id);
  return id;
}

export async function call<T>(ws: string, path: string, body?: unknown, method?: "POST"): Promise<T> {
  const response = await fetch(path, {
    method: method ?? (body === undefined ? "GET" : "POST"),
    headers: { "X-Workspace": ws, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail ?? `Request failed (${response.status})`);
  return response.json();
}

export type Session = { number: number; pulses: number; planned_pulses: number; pauses: number; max_offset_mm: number; outcome: string; phq9: number | null };
export type Patient = { code: string; age: number; motor_threshold: number; planned: number; done: number; baseline: number | null; latest: number | null; status: string; sessions: Session[] };
export type SyncView = { online: boolean; records: { id: string; bytes: number; preview: string; sent: boolean }[]; audit: { event: string; detail: string; at: string }[]; result?: string };
export type Live = {
  state: "ready" | "running" | "paused" | "stopped" | "completed";
  pulses: number; total: number; x: number; y: number; tilt: number; offset: number; pauses: number;
  reason: string; guidance: string; can_start: boolean; can_resume: boolean; error: string; saved: boolean;
  events: { pulse: number; text: string }[];
};
