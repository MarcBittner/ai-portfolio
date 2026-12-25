export async function post<T>(path: string, body: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60_000) });
  } catch {
    throw new Error("The server did not answer. Your settings are kept in this browser. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(data?.error ?? `The server answered ${r.status}. Try again in a moment.`);
  return data as T;
}
