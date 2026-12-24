export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      ...(body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }),
      signal: AbortSignal.timeout(40_000),
    });
  } catch {
    throw new Error("The server did not answer. Wait a moment and try again.");
  }
  const d = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof d?.detail === "string" ? d.detail : "The server could not do this. Try again.");
  if (d === null) throw new Error("The server's answer could not be read. Try again.");
  return d as T;
}
