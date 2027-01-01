import type { Sample, View, Workspace } from "./types";

export class Problem extends Error {
  constructor(message: string, readonly problems: string[] = [], readonly view?: View) {
    super(message);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(`/api/${path}`, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Problem("The server did not answer. Nothing was changed or sent. Try again.");
  }
  const got = await reply.json().catch(() => null);
  if (!reply.ok || !got) {
    throw new Problem(got?.error ?? "The server could not do this. Nothing was changed or sent. Try again.", got?.problems, got?.view);
  }
  return got as T;
}

export const getSample = () => call<Sample>("sample");
export const post = <T,>(path: string, workspace: Workspace, more: object = {}) => call<T>(path, { workspace, ...more });

const KEY = "outreach-doubt-desk-1";
let memory: string | null = null;

// The stored desk is read again before each step, so two tabs of one visitor act on the same desk.
export function stored(): Workspace | null {
  try {
    memory = localStorage.getItem(KEY) ?? memory;
  } catch { /* storage is blocked: this tab keeps its own copy */ }
  try {
    return memory ? JSON.parse(memory) as Workspace : null;
  } catch {
    return null;
  }
}

export function store(ws: Workspace) {
  memory = JSON.stringify(ws);
  try {
    localStorage.setItem(KEY, memory);
  } catch { /* as above */ }
}

export const onOtherTab = (then: () => void) => {
  const hear = (e: StorageEvent) => { if (e.key === KEY) then(); };
  window.addEventListener("storage", hear);
  return () => window.removeEventListener("storage", hear);
};
