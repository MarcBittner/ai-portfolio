export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Error("The server did not answer. Your code is still here. Try again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Error(res.status < 500 && data?.message ? data.message : `The server answered ${res.status}. Try again.`);
  return data as T;
}
