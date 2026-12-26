export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? { signal }
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server did not answer. Your work is kept in this browser.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) throw new Error(data?.error ?? `The server answered ${reply.status}.`);
  return data as T;
}
