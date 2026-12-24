import type { Answer, HireOption, Imported, Plan, Setup } from "./types";

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The planner did not answer. Check the connection and press Try again.");
  }
  const data = await r.json().catch(() => null);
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
