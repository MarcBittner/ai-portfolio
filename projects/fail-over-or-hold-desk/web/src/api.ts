async function read<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 30_000);
  signal?.addEventListener("abort", () => stop.abort());
  const init = body === undefined ? { signal: stop.signal } : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: stop.signal,
  };
  let r: Response, data;
  try {
    r = await fetch(path, init);
    data = await r.text();
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server did not answer. Your inputs are kept in this browser. Try again in a moment.");
  } finally {
    clearTimeout(timer);
  }
  try { data = JSON.parse(data); } catch { data = null; }
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : `The server could not answer (${r.status}). Your inputs are kept in this browser. Try again in a moment.`);
  return data as T;
}
export default read;
