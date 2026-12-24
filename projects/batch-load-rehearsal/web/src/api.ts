export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is kept in this browser. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.detail && typeof data.detail === "string" ? data.detail : `The server answered with an error (${r.status}). Try again in a moment.`);
  return data as T;
}
