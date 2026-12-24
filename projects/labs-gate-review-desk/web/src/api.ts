export class ApiError extends Error {
  constructor(message: string, readonly refused: boolean) { super(message); }
}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? { signal } : {
      method: "POST", signal, headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError("The server did not answer. It may be waking up.", false);
  }
  const data = await res.json().catch(() => null);
  if (res.ok && data) return data as T;
  throw new ApiError(data?.error ?? "The server could not answer. It may be waking up.", Boolean(data?.error));
}
