export async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    signal: AbortSignal.timeout(20_000),
    ...(body === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  }).catch(() => { throw new Error("The server did not answer. Your settings are still here. Try again."); });
  if (!response.ok) {
    const detail = await response.json().then((d) => d.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : `The server could not do this (code ${response.status}). Try again.`);
  }
  return response.json() as Promise<T>;
}
