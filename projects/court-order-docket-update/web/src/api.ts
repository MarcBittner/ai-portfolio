import type { Start, Workspace } from "./types";

const SLOT = "court-order-docket-update";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "The server did not answer. Your work is safe in this browser. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const detail = data?.detail;
    throw new ApiError(r.status, typeof detail === "string" ? detail : "The server could not use this input. Check the dates and numbers.");
  }
  if (data === null) throw new ApiError(0, "The server is starting. Try again in a moment.");
  return data as T;
}

function saved(): Workspace | null {
  try {
    return JSON.parse(localStorage.getItem(SLOT) ?? "null");
  } catch {
    return null;
  }
}

/** The browser keeps a copy of its calendar, so a server restart loses nothing. */
export function keep(w: Workspace): Workspace {
  const old = saved();
  if (!old || old.id !== w.id || old.version <= w.version) {
    try { localStorage.setItem(SLOT, JSON.stringify(w)); } catch { /* storage is off: the server copy still works */ }
  }
  return w;
}

export const start = () => call<Start>("/api/start");

export async function open(): Promise<Workspace> {
  const copy = saved();
  if (!copy) return keep(await call<Workspace>("/api/workspaces", {}));
  try {
    return keep(await call<Workspace>(`/api/workspaces/${copy.id}`));
  } catch (e) {
    if (!(e instanceof ApiError) || (e.status !== 410 && e.status !== 422)) throw e;
    return restore(copy);
  }
}

async function restore(copy: Workspace | null): Promise<Workspace> {
  if (copy) {
    try {
      return keep(await call<Workspace>("/api/workspaces", { copy }));
    } catch (e) {
      if (!(e instanceof ApiError) || e.status !== 422) throw e;
      localStorage.removeItem(SLOT);
    }
  }
  return keep(await call<Workspace>("/api/workspaces", {}));
}

/** Sends one change. After a server restart it hands the copy back first and then repeats the change. */
export async function send<T>(w: Workspace, path: string, body: object): Promise<T> {
  const url = `/api/workspaces/${w.id}${path}`;
  try {
    return await call<T>(url, body);
  } catch (e) {
    if (!(e instanceof ApiError) || e.status !== 410) throw e;
    await restore(saved() ?? w);
    return call<T>(url, body);
  }
}

export const reload = async (w: Workspace) => {
  try {
    return keep(await call<Workspace>(`/api/workspaces/${w.id}`));
  } catch (e) {
    if (e instanceof ApiError && e.status === 410) return restore(saved() ?? w);
    throw e;
  }
};
