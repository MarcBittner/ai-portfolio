import type { Check, Desk, EmailReading, Load, Work } from "./types";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

function newId(): string {
  // randomUUID needs https; a plain http address on a local network has none.
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6]! & 0x0f) | 0x40;
  b[8] = (b[8]! & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

export function stored(kind: "localStorage" | "sessionStorage", key: string): string | null {
  try {
    return window[kind].getItem(key);
  } catch {
    return null;
  }
}
export function store(kind: "localStorage" | "sessionStorage", key: string, value: string): void {
  try {
    window[kind].setItem(key, value);
  } catch {
    // Private mode or a full store: the page works on, it only forgets on reload.
  }
}

let workspace = stored("localStorage", "workspace") ?? "";
if (!/^[0-9a-f-]{36}$/.test(workspace)) {
  workspace = newId();
  store("localStorage", "workspace", workspace);
}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const form = body instanceof FormData;
  let r: Response;
  const stop = new AbortController();
  setTimeout(() => stop.abort(), 45000);
  signal?.addEventListener("abort", () => stop.abort());
  try {
    r = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "X-Workspace": workspace, ...(body === undefined || form ? {} : { "content-type": "application/json" }) },
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
      signal: stop.signal,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError("The server did not answer. Your answers are kept in this page.", 0);
  }
  const data: unknown = await r.json().catch(() => null);
  if (!r.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    throw new ApiError(typeof detail === "string" ? detail : "The server could not do this. Try again.", r.status);
  }
  if (data === null) throw new ApiError("The server sent an answer that cannot be read. Try again.", r.status);
  return data as T;
}

const wire = ({ reading, ...w }: Work) => ({ ...w, claims: reading?.claims });

export const getDesk = () => call<Desk>("desk");
export const runCheck = (w: Work, signal: AbortSignal) => call<Check>("check", wire(w), signal);
export const loadFile = (w: Work, version: number, key: string) => call<Load>("load", { ...wire(w), version, key });
export const undoLoad = (vendor: string, load: number) => call<Load>("undo", { vendor, load });
export const resetStore = () => call<{ detail: string }>("reset", {});
export const readEmail = (vendor: string, text: string) => call<EmailReading>("email", { vendor, text });
export function readFile(source: File | string): Promise<{ name: string; grid: string[][] }> {
  const f = new FormData();
  if (typeof source === "string") f.set("text", source);
  else f.set("file", source);
  return call("read", f);
}
export { newId };
