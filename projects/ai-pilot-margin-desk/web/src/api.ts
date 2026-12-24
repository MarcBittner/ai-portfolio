export class ApiError extends Error {}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError("The server does not answer. Your numbers are still here. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new ApiError(data?.error ?? "The server is starting. Try again in a few seconds.");
  return data as T;
}
