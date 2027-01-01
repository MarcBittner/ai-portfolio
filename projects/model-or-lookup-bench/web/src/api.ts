export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Check your connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(data?.message ?? "The server could not do that. Try again in a moment.");
  return data as T;
}
