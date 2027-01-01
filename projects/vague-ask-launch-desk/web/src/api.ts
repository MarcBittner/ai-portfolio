import type { Answer, Event } from "./types";

const KEY = "vague-ask-launch-desk";
type Kept = { id: string; events: Event[] };

export class Refused extends Error {
  constructor(message: string, readonly status: number, readonly stale = false) { super(message); }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new Refused("The server cannot be reached. Your desk is kept in this browser. Try again in a moment.", 0);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.error ?? "The server gave no usable answer. Try again in a moment.", r.status, data?.stale);
  return data as T;
}

function keep(a: Answer): Answer {
  try { localStorage.setItem(KEY, JSON.stringify({ id: a.id, events: a.events } satisfies Kept)); } catch { /* private mode: the desk lives on the server only */ }
  return a;
}

function kept(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return k && typeof k.id === "string" && Array.isArray(k.events) ? k : null;
  } catch { return null; }
}

/** Opens the kept desk. A server that was restarted gets its steps back from this browser. */
export async function open(): Promise<Answer> {
  const k = kept();
  if (k) {
    try { return keep(await call<Answer>("GET", `/api/desks/${encodeURIComponent(k.id)}`)); }
    catch (e) { if (!(e instanceof Refused) || e.status !== 404) throw e; }
    try { return keep(await call<Answer>("POST", "/api/desks", k)); }
    catch (e) { if (!(e instanceof Refused) || ![409, 413, 422].includes(e.status)) throw e; }
  }
  return keep(await call<Answer>("POST", "/api/desks", {}));
}

async function withDesk<T>(now: Answer, send: () => Promise<T>): Promise<T> {
  try { return await send(); }
  catch (e) {
    if (!(e instanceof Refused) || e.status !== 404) throw e;
    await call("POST", "/api/desks", { id: now.id, events: now.events });
    return send();
  }
}

export const step = async (now: Answer, event: Event) =>
  keep(await withDesk(now, () => call<Answer>("POST", `/api/desks/${now.id}/steps`, { seq: now.seq, event })));

/** The address the launched tool answers on. The page uses the same one as any other caller. */
export const request = async (now: Answer, row: Record<string, unknown>) => {
  await withDesk(now, () => call("POST", `/api/desks/${now.id}/requests`, row));
  return open();
};

export async function reset(now: Answer): Promise<Answer> {
  await call("DELETE", `/api/desks/${now.id}`);
  try { localStorage.removeItem(KEY); } catch { /* nothing was kept */ }
  return open();
}
