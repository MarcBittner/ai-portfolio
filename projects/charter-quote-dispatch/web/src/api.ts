export type Result<T> = { data: T; error?: undefined } | { data?: undefined; error: string };

export async function api<T>(path: string, body?: object): Promise<Result<T>> {
  try {
    const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
    const json = await res.json();
    return res.ok ? { data: json as T } : { error: json.error ?? `The request failed (${res.status})` };
  } catch {
    return { error: "The desk did not answer. Try again in a moment." };
  }
}
