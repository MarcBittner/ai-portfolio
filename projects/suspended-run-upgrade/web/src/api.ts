import type { Change, Covers, Fate } from "../../server/compare";

export type Verdict = "moves" | "ask" | "stays";
export type Ask = { id: number; run: number; step: string; version: number; covers: Covers; state: "open" | "yes" | "no" | "replaced"; replaced_by: number | null };
export type Entry = { step: string; kind: string; state: "done" | "skipped"; input: unknown; output: Record<string, unknown>; tokens: number; by: string; at: string };
export type Run = {
  id: number; version: number; status: "running" | "waiting" | "done" | "refused" | "stuck"; waiting: string | null; until: string | null;
  source: string; event: Record<string, string>; input: Record<string, string>; note: string | null; journal: Entry[]; asks: Ask[];
};
export type Checked = {
  run: number; state: "checked" | "started" | "moved" | "stayed" | "changed"; verdict: Verdict; reason: string; marks: { step: string; fate: Fate }[]; changes: Change[];
  effects: { step: string; tool: string }[]; waiting: string; until: string | null; asks: Covers | null; modelCalls: number;
};
export type State = {
  clock: string;
  note: string;
  live: number;
  draft: string;
  mark: string;
  model: "connected" | "none";
  runs: Run[];
  plan: { version: number; runs: Checked[] } | null;
  job: { version: number; state: "running" | "stopped" | "done"; workers: number } | null;
  outside: { key: string; run: number; tool: string; input: Record<string, unknown>; calls: number; at: string }[];
  versions: { version: number; source: string; steps: { id: string; kind: string }[] }[];
};
export type { Change, Covers, Fate };

export class Refused extends Error {
  constructor(message: string, readonly status: number, readonly problems: { line: number | null; text: string }[] = []) {
    super(message);
  }
}

const SPACE = "suspended-run-upgrade/space";
const SAVED = "suspended-run-upgrade/saved";
const keep = (key: string, value: string | null) => {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // Private windows may refuse storage. The page then works until the server is stopped.
  }
};
const kept = (key: string) => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};
let space = kept(SPACE);

async function request<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "content-type": "application/json", ...(space && { "x-space": space }) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Refused("The server does not answer. Your work is kept in this browser. Try again in a moment.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Refused(data?.detail ?? "The server gave no usable answer. Try again.", res.status, data?.problems);
  return data as T;
}

async function open(saved: string | null): Promise<State> {
  const state = await request<State & { space: string }>("spaces", saved ? { saved: JSON.parse(saved) } : {});
  space = state.space;
  keep(SPACE, space);
  return state;
}

/** The server may have been stopped since the last press. Then the kept work goes back first. */
async function reopen(): Promise<State> {
  try {
    return await open(kept(SAVED));
  } catch (e) {
    if (e instanceof Refused && e.status !== 422) throw e;
    keep(SAVED, null);
    return open(null);
  }
}

const save = () => fetch("/api/saved", { headers: { "x-space": space! } }).then(async (r) => r.ok && keep(SAVED, await r.text())).catch(() => undefined);

export async function load(): Promise<State> {
  if (!space) return open(null);
  try {
    return await request<State>("state");
  } catch (e) {
    if (e instanceof Refused && e.status === 410) return reopen();
    throw e;
  }
}

export async function act(path: string, body: unknown): Promise<State & { run?: number; known?: boolean }> {
  try {
    const state = await request<State>(path, body);
    await save();
    return state;
  } catch (e) {
    if (!(e instanceof Refused) || e.status !== 410) throw e;
    await reopen();
    const state = await request<State>(path, body);
    await save();
    return state;
  }
}

/** Gives the sample back, and a way to return to the work that was on the page. */
export async function reset(): Promise<{ state: State; undo: () => Promise<State> }> {
  await save();
  const before = kept(SAVED);
  const state = await open(null);
  keep(SAVED, null);
  return { state, undo: () => open(before) };
}

export const tools = () => request<{ name: string; about: string; params: string[]; effect: boolean }[]>("tools");
