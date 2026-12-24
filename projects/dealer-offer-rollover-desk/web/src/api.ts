import type { LineError } from "./types";

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, message: string, readonly lines: LineError[]) { super(message); }
}

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "offline", "The desk cannot be reached. Check your connection and try again.", []);
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(r.status, data.code ?? "error", data.message ?? `The desk answered with an error (${r.status}). Nothing was changed.`, data.lines ?? []);
  return data as T;
}

const KEY = "offer-desk-id";
let desk = "";
try { desk = localStorage.getItem(KEY) ?? ""; } catch { /* storage can be blocked; the desk then lasts as long as the page */ }

export const hasDesk = () => desk !== "";
export async function openDesk() {
  desk = (await call<{ id: string }>("POST", "/api/desks")).id;
  try { localStorage.setItem(KEY, desk); } catch { /* see above */ }
}
export const api = <T,>(method: string, path = "", body?: unknown) => call<T>(method, `/api/desk/${desk}${path}`, body);
/** For reads outside the main load: when the desk is gone, the page is told to open a new one. */
export const look = <T,>(method: string, path: string, body?: unknown) => api<T>(method, path, body).catch((e) => {
  if (e instanceof ApiError && e.code === "no_desk") window.dispatchEvent(new Event("desk-gone"));
  throw e;
});
export const query = (o: Record<string, string>) => "?" + new URLSearchParams(o).toString();
