import type { Files, Live, Report, Step } from "./types";

/** The server read the request and said no: sending the same again cannot help. */
export class Refused extends Error {}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  const stop = AbortSignal.timeout(60_000);
  try {
    res = await fetch(path, body === undefined ? { signal: stop } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: stop,
    });
  } catch {
    throw new Error("The server did not answer. Your files are still here. Try again in a moment.");
  }
  const data = await res.json().catch(() => null);
  if (res.status === 422 && data?.error) throw new Refused(data.error);
  if (!res.ok || data === null) throw new Error(data?.error ?? "The server could not do this. Try again in a moment.");
  return data as T;
}

export const getSample = () => call<{ files: Files; base: Files }>("/api/sample");
export const check = (files: Files, base: Files | null, traffic: number) =>
  call<Report>("/api/check", { files, base, traffic });
export const live = (files: Files, base: Files | null, traffic: number, steps: Step[]) =>
  call<Live>("/api/live", { files, base, traffic, steps });
