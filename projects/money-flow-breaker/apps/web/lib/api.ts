import type { Frame, Kind, Question, Verdict } from 'money-flow-breaker';

export type Guards = Record<string, boolean>;
export interface SmallCase {
  id: string;
  verdict: Verdict;
  says: string | null;
}
export interface Cell {
  row: string;
  kind: Kind;
  verdict: Verdict;
  cases: SmallCase[];
}
export interface MapView {
  guards: Guards;
  wrong: number;
  total: number;
  asks: number;
  ms: number;
  runsPerSecond: number;
  ranAt: string;
  cells: Cell[];
}
export interface State {
  ready: boolean;
  failure: string | null;
  first: MapView | null;
  safe: MapView | null;
  worst: string;
  agentText: string | null;
  rows: { id: string; title: string }[];
  kinds: Kind[];
  guards: { id: string; label: string; because: string }[];
  memoryMb: { mb: number; of: string };
}
export interface Replay {
  runId: string;
  caseId: string;
  guards: Guards;
  answers: string[];
  verdict: Verdict;
  problems: string[];
  frames: Frame[];
  from: number;
  wrong: boolean;
}
export interface Entry {
  movement: string;
  account: string;
  cents: number;
  reference: string;
  reverses: string | null;
  memo: string;
}
export interface Item extends Question {
  runId: string;
  caseId: string;
  answer: string | null;
}
export interface Task<P, R> {
  id: string;
  state: 'waiting' | 'running' | 'done' | 'failed' | 'stopped';
  place: number;
  progress: P | null;
  result: R | null;
  error: string | null;
}
export interface Progress {
  done: number;
  total: number;
  wrong: number;
  runsPerSecond: number;
}
export interface PairsResult {
  pairs: { cases: number; wrong: number; asks: number };
  singlesWrong: number;
  onlyTogether: number;
  examples: SmallCase[];
  ms: number;
  runsPerSecond: number;
}
export interface KillStep {
  ms: number;
  text: string;
  pid: number | null;
}
export interface KillResult {
  steps: KillStep[];
  killToFinishedMs: number;
  told: string;
  ours: number;
  theirs: number;
  abandoned: { ours: number; theirs: number };
}

export async function call<T>(method: 'GET' | 'POST' | 'DELETE', path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    method,
    ...(body === undefined ? {} : { headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }),
  });
  const data = (await response.json().catch(() => ({}))) as T & { message?: string };
  if (!response.ok) throw new Error(data.message ?? `The server answered ${response.status}.`);
  return data;
}

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Start something that may stand in line, and hear about it until it ends or `still` says that nobody wants it any more. */
export async function follow<P, R>(path: string, body: { guards: Guards; again?: boolean }, hear: (t: Task<P, R>) => void, still: () => boolean): Promise<Task<P, R>> {
  let task = await call<Task<P, R>>('POST', path, body);
  hear(task);
  while (task.state === 'waiting' || task.state === 'running') {
    await wait(300);
    if (!still()) return task;
    task = await call<Task<P, R>>('GET', `tasks/${task.id}`);
    hear(task);
  }
  if (task.state === 'failed') throw new Error(task.error ?? 'The run failed.');
  return task;
}

/** "buy/move the money: crash [account]" for people: the row's title, then the step. */
export const caseTitle = (state: Pick<State, 'rows'>, id: string) =>
  id
    .replace(/ \[[^\]]+\]$/, '')
    .split(' + ')
    .map((part) => {
      const row = state.rows.find((r) => part.startsWith(`${r.id}/`));
      return row ? `${row.title}: ${part.slice(row.id.length + 1)}` : part;
    })
    .join(' + ');

export const allGuards = (state: State, on: boolean): Guards => Object.fromEntries(state.guards.map((g) => [g.id, on]));
export const sameGuards = (a: Guards, b: Guards) => Object.keys(a).every((k) => a[k] === b[k]);
