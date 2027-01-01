export async function api<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check your connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail
      : r.status === 422 ? "That input cannot be used. Check the length and the date." : "The server could not do that. Try again.");
  }
  return data as T;
}
