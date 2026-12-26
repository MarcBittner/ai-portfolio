export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? {} : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Error("The desk did not answer. Nothing was changed. Press the button again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Refused(typeof data?.detail === "string" ? data.detail : "The desk could not do that. Press the button again.");
  return data as T;
}
