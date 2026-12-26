/** `refused` is true when the server read the request and said no; false when it could not be reached or broke. */
export class CallError extends Error {
  constructor(message: string, readonly refused = false) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new CallError("The server did not answer. Your work is still here. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new CallError(data?.detail ?? "The server could not do that. Your work is still here. Try again.", r.status === 422);
  return data as T;
}
