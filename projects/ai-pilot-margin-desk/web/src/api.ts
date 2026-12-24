export class ApiError extends Error {
  /** refused: the server read the request and said no, so sending it again will not help. */
  constructor(message: string, readonly refused = false) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  const signal = AbortSignal.timeout(40_000); // longer than the server waits for a model
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch {
    throw new ApiError("The server does not answer. Your numbers are still here. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new ApiError(data?.error ?? "The server is starting. Try again in a few seconds.", r.status === 422);
  return data as T;
}
