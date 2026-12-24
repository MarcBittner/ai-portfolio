export interface Step { name: string; deps: string[]; seconds: number; gate: boolean; image: string }
export interface Finding { level: "error" | "warn"; step: string; control: string; text: string }
export interface Report {
  pipeline: { name: string; about: string; steps: Step[] };
  findings: Finding[];
  path: { wall: number; steps: string[] };
  fixed: { wall: number; steps: string[] };
  savings: { step: string; text: string; saves: number }[];
}
export interface RunRow { id: string; pipeline: string; status: string; author: string }
export interface Runs { runs: RunRow[]; workerUp: boolean; workerNumber: number }
export interface StepState {
  name: string; gate: boolean; status: string; start: number; end: number; attempts: number; error?: string;
}
export interface Run {
  id: string;
  summary: string;
  state: { pipeline: string; author: string; commit: string; status: string; steps: StepState[] | null;
    events: { seq: number; at: string; type: string; step?: string; actor?: string; detail?: string; hash: string }[] | null };
  applied: Record<string, number>;
  skipped: Record<string, number>;
  path: { wall: number; steps: string[] };
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: `the console answered ${res.status}` }));
  if (!res.ok) throw new Error(data.error ?? `the console answered ${res.status}`);
  return data as T;
}
