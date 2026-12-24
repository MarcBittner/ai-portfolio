import type { Change, CheckAnswer, Preview, Question, State, Tables } from "./types";

export class ApiError extends Error {
  constructor(readonly status: number, readonly errors: string[]) { super(errors.join(" ")); }
}

const keep = {
  read(key: string): string | null { try { return localStorage.getItem(key); } catch { return null; } },
  write(key: string, value: string) { try { localStorage.setItem(key, value); } catch { /* A full or blocked store only costs the copy. */ } },
};

function newId(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  const hex = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

const id = keep.read("access-desk-id") ?? newId();
keep.write("access-desk-id", id);

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/desks/${id}/${path}`, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new ApiError(0, ["The server cannot be reached. Try again in a moment."]);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new ApiError(response.status, data?.errors ?? [response.status === 413 ? "That is too large to send. The limit is 2 MB." : "The server is starting. Try again in a moment."]);
  return data as T;
}

function remember(state: State): State {
  keep.write("access-desk-copy", JSON.stringify(state.copy));
  return state;
}

function copyHere(): unknown {
  try { return JSON.parse(keep.read("access-desk-copy") ?? "null"); } catch { return null; }
}

export async function open(): Promise<State> {
  return remember(await call<State>("open", { copy: copyHere() }));
}

/** The server forgets idle desks and everything on a restart. The copy in this browser brings the desk back, then the call runs again. */
async function onDesk<T>(run: () => Promise<T>): Promise<T> {
  try {
    return await run();
  } catch (e) {
    if (!(e instanceof ApiError) || e.status !== 404) throw e;
    await open();
    return run();
  }
}

export const preview = (stamp: string, change: Change) => onDesk(() => call<Preview>("preview", { stamp, change }));
export const publish = (stamp: string, change: Change, reason: string) => onDesk(() => call<State>("publish", { stamp, change, reason })).then(remember);
export const check = (q: Question) => onDesk(() => call<CheckAnswer>("check", q));
export const tables = () => onDesk(() => call<Tables>("tables"));
export const useTables = (t: Tables) => call<State>("tables", t).then(remember);
export const reset = () => call<State>("reset", {}).then(remember);
