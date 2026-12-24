import type { Problem } from "./types";

export class ApiError extends Error {
  constructor(readonly problem: Problem) { super(problem.error); }
}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? { signal } : { method: "POST", body: JSON.stringify(body), signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError({ error: "The review service does not answer. Your changes are kept in this browser. Try again in a moment." });
  }
  const data = await reply.json().catch(() => ({ error: `The review service answered ${reply.status}.` }));
  if (!reply.ok) throw new ApiError(data as Problem);
  return data as T;
}
