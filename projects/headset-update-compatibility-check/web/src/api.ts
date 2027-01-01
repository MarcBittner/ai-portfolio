export interface Update { id: string; name: string }
export interface Replay { app: string; headsets: number; sent: number; refused: number; path: string; request: string; status: number; response: string }
export interface Report {
  update: string; name: string; ship: boolean; agree: boolean; verdict: string; reason: string;
  changes: { sign: string; text: string }[];
  findings: { version: string; breaking: boolean; text: string }[];
  replays: Replay[];
}
export interface LearnerRow {
  learner: string; headset: number; app: string; online: boolean; score: number; max: number;
  counted: number; steps: number; late: number; waiting: number; missing: string[];
}
export interface ClassView {
  classId: string; runsOn: string; closed: boolean; dropped?: number; lastEvent: string;
  counters: { sent: number; stored: number; repeats: number; refused: number };
  learners: LearnerRow[]; refusals: string[]; blocked: Record<string, string>;
}

export async function call<T>(url: string, body?: unknown, token?: string): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers['Authorization'] = `Bearer ${token}`;
  let answer: Response;
  try {
    answer = await fetch(url, { method: body === undefined ? 'GET' : 'POST', headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new Error('The service did not answer. Try again in a moment.');
  }
  if (answer.status === 401) throw new Error("This class has expired. Press 'Reset sample data'.");
  if (!answer.ok) {
    const problem = await answer.json().catch(() => undefined);
    throw new Error(problem?.detail ?? 'The service could not do that. Try again in a moment.');
  }
  return answer.json() as Promise<T>;
}
