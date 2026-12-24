import type { Decisions, Fault, LiveState, Plan, SetAside } from "./types";

/** No answer at all: the page keeps trying by itself. */
export class Offline extends Error {}

export class ApiError extends Error {
  constructor(message: string, readonly line?: number) {
    super(message);
  }
}

function makeId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
}

function workspace(): string {
  // Storage is off in some private windows. A reload then starts with a fresh table.
  try {
    const kept = localStorage.getItem("workspace") ?? makeId();
    localStorage.setItem("workspace", kept);
    return kept;
  } catch {
    return makeId();
  }
}

const id = workspace();

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "x-workspace": id, "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Offline("The server cannot be reached. Trying again...");
  }
  const data = await response.json().catch(() => ({ error: `The server answered ${response.status}.` }));
  if (response.status === 413) throw new ApiError("The model is longer than 20,000 characters.");
  if (response.status >= 500) throw new Offline("The server is restarting. Trying again...");
  if (!response.ok) throw new ApiError(data.error ?? `The server answered ${response.status}.`, data.line);
  return data as T;
}

export const api = {
  state: () => call<LiveState>("/api/state"),
  plan: (model: string, decisions: Decisions) => call<{ plan: Plan }>("/api/plan", { model, decisions }),
  rollout: (model: string, decisions: Decisions, fault: Fault) => call("/api/rollout", { model, decisions, fault }),
  resume: () => call("/api/rollout/resume", {}),
  abandon: () => call("/api/rollout/abandon", {}),
  setAside: () => call<{ set_aside: SetAside | null }>("/api/set-aside"),
  deploy: (model: string) => call("/api/deploy", { model }),
  reset: () => call("/api/reset", {}),
};
