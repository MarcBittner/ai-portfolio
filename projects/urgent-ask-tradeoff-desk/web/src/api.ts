export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your plan is still in this browser. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  }
  return data as T;
}
