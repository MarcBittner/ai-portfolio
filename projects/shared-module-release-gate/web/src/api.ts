import type { Draft, Result } from "./types";

/** The server answered and refused: the message is for the reader. */
export class Refused extends Error {}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  if (body?.error) throw new Refused(body.error);
  throw new Error(`The server answered ${response.status}.`);
}

/** The demo sleeps when nobody looks, so the first call may need a few tries. */
export async function loadSample(tries = 6): Promise<Draft> {
  for (let i = 1; ; i++) {
    try {
      return await call<Draft>("/api/sample");
    } catch (e) {
      if (i === tries) throw e;
      await new Promise((r) => setTimeout(r, 1500));
    }
  }
}

export const check = (draft: Draft, signal: AbortSignal) =>
  call<Result>("/api/check", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(draft), signal,
  });
