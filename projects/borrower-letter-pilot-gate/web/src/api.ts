export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your work is still here. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(data?.detail ?? "The server could not do that. Your work is still here. Try again.");
  return data as T;
}
