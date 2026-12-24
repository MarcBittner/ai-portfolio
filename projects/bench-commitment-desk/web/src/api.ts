/** `refused` is true when the server read the request and said no, so asking again would not help. */
export class ApiError extends Error {
  constructor(message: string, readonly refused = false) { super(message); }
}

async function send<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(90_000),
    });
  } catch {
    throw new ApiError("The server did not answer. Your plan is safe in this browser. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Your plan is safe in this browser. Try again.`, r.status < 500);
  return data as T;
}
export const get = <T,>(path: string) => send<T>(path);
export const post = <T,>(path: string, body: unknown) => send<T>(path, body);
