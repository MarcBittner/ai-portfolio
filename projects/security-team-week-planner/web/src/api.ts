import type { Answer, HireOption, Imported, Plan, Setup } from "./types";

const TIMEOUT = 60_000; // longer than the server's own wait and solving time together

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response, data;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), TIMEOUT);
  signal?.addEventListener("abort", () => stop.abort());
  try {
    r = await fetch(path, body === undefined ? { signal: stop.signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: stop.signal,
    });
    data = await r.json().catch(() => null);
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The planner did not answer. Check the connection and try again.");
  } finally {
    clearTimeout(timer);
  }
  if (!r.ok || data === null) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `The planner answered with status ${r.status}.`);
  }
  return data as T;
}

export const getSample = () => call<Setup>("/api/sample");
export const getPlan = (setup: Setup, answers: Answer[], signal: AbortSignal) =>
  call<Plan>("/api/plan", { setup, answers }, signal);
export const getHire = (setup: Setup, answers: Answer[]) =>
  call<{ options: HireOption[] }>("/api/hire", { setup, answers });
export const importTable = (text: string) => call<Imported>("/api/import", { text });
