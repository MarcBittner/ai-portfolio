export interface Field { label: string; a: string; b: string; mark: 'same' | 'different' | 'missing' }
interface Side { clinic: string; name: string; visits: number }
export interface State {
  counts: { received: number; filed: number; held: number; stopped: number; queued: number; patients: number; visits: number };
  chartDown: boolean;
  canBreak: boolean;
  resend: { delivered: number; before: { patients: number; visits: number } } | null;
  case: { ref: string; records: Side[]; rule: string; fields: Field[] } | null;
  cases: number;
  messages: { source: string; id: string; clinic: string; what: string; status: string; note: string; deliveries: number }[];
  merges: { link: number; by: string; rule: string; name: string; records: { clinic: string; name: string }[]; visits: { clinic: string; day: string; reason: string }[] }[];
  loosenings: { id: string; label: string }[];
  proposals: { wrong: boolean; records: Side[]; fields: Field[] }[];
  queue: {
    waiting: number; delayed: number; active: number; failed: number; oldestSeconds: number;
    jobs: { source: string; id: string; clinic: string; state: string; tries: number; maxTries: number; error: string; waitSeconds: number | null }[];
  };
}

let visit = sessionStorage.getItem('visit') ?? '';

async function call<T>(path: string, body?: unknown): Promise<T> {
  const answer = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'content-type': 'application/json', 'x-visit': visit },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await answer.json().catch(() => ({ error: 'The app did not answer. Try again.' }));
  if (!answer.ok) throw Object.assign(new Error(data.error), { status: answer.status });
  return data as T;
}

let starting: Promise<void> | undefined;
export function start(): Promise<void> {
  starting ??= call<{ visit: string }>('/api/start', {}).then((r) => {
    visit = r.visit;
    sessionStorage.setItem('visit', visit);
  }).finally(() => { starting = undefined; });
  return starting;
}

export async function load(loosen: string): Promise<State> {
  if (!visit) await start();
  try {
    return await call<State>(`/api/state?loosen=${encodeURIComponent(loosen)}`);
  } catch (error) {
    if ((error as { status?: number }).status !== 404) throw error;
    await start();
    return call<State>(`/api/state?loosen=${encodeURIComponent(loosen)}`);
  }
}

export const act = (path: string, body: unknown = {}) => call(path, body);
export const traceOf = (source: string, id: string) => call<{ lines: string[] }>(`/api/trace/${source}/${id}`);
