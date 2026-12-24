export class ApiError extends Error {
  constructor(message: string, readonly gone: boolean, readonly freeIn?: number) { super(message); }
}

export async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: typeof body === "object" ? { "content-type": "application/json" } : undefined,
      body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server does not answer. Try again in a moment.", false);
  }
  const value = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok) throw new ApiError(value?.error ?? `The server answered ${response.status}.`, value?.gone === true, value?.free_in);
  return value as T;
}
