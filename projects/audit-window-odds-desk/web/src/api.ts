export async function call<T>(path: string, body?: object, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal } : { signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server did not answer. Try again in a moment");
  }
  const text = await r.text();
  let data: { error?: string } | null = null;
  try {
    data = JSON.parse(text);
  } catch {
    /* not JSON: handled below */
  }
  if (!r.ok || data === null) throw new Error(data?.error ?? "The server could not answer this. Try again in a moment");
  return data as T;
}
