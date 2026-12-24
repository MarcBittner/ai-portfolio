import type { Check, Files, Plan } from "./types";

export interface Problem {
  file: string | null;
  line: number | null;
  message: string;
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  const signal = AbortSignal.timeout(75_000);
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal } : { signal });
  } catch {
    throw { file: null, line: null, message: "The server did not answer. Try again in a moment." } satisfies Problem;
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw { file: data?.file ?? null, line: data?.line ?? null, message: data?.message ?? "The server could not answer. Try again in a moment." } satisfies Problem;
  return data as T;
}

export const getSample = () => call<{ files: Files }>("/api/sample");
export const check = (files: Files, turnout: number) => call<Check>("/api/check", { files, turnout });
export const makePlan = (files: Files, turnout: number, day: number, refused: string[]) =>
  call<Plan>("/api/plan", { files, turnout, day, refused });
