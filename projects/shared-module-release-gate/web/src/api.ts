import type { Draft, Result } from "./types";

/** The server answered and refused: the message is for the reader. */
export class Refused extends Error {}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const limit = AbortSignal.timeout(20_000);
  const response = await fetch(path, { ...init, signal: init?.signal ? AbortSignal.any([init.signal, limit]) : limit });
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  if (body?.error) throw new Refused(body.error);
  throw new Error(`The server answered ${response.status}.`);
}

/** The demo sleeps when nobody looks, so a call may need a few tries. */
async function awake<T>(path: string, init?: RequestInit, tries = 5): Promise<T> {
  for (let i = 1; ; i++) {
    try {
      return await call<T>(path, init);
    } catch (e) {
      if (i === tries || e instanceof Refused || (e as Error).name === "TimeoutError" || init?.signal?.aborted) throw e;
      await new Promise((r) => setTimeout(r, 1500));
    }
  }
}

export const loadSample = () => awake<Draft>("/api/sample");

export const check = (draft: Draft, signal: AbortSignal) =>
  awake<Result>("/api/check", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(draft), signal,
  });
