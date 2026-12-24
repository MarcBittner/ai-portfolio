import type { Problem } from "./types";

export class ApiError extends Error {
  /** @param status 0 when no answer came */
  constructor(readonly problem: Problem, readonly status = 0) { super(problem.error); }
}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal, waitMs = 45_000): Promise<T> {
  let reply: Response;
  // A server that vanishes without closing the connection would leave the page waiting for ever.
  const limit = new AbortController();
  const timer = setTimeout(() => limit.abort(), waitMs);
  signal?.addEventListener("abort", () => limit.abort());
  try {
    reply = await fetch(path, body === undefined ? { signal: limit.signal } : { method: "POST", body: JSON.stringify(body), signal: limit.signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError({ error: "The review service does not answer. Your changes are kept in this browser. Try again in a moment." });
  } finally {
    clearTimeout(timer);
  }
  const data = await reply.json().catch(() => ({ error: `The review service answered ${reply.status}.` }));
  if (!reply.ok) throw new ApiError(data as Problem, reply.status);
  return data as T;
}
