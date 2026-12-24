export class Refused extends Error {
  constructor(readonly errors: string[]) {
    super(errors.join(" "));
  }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new Refused(["The server did not answer. Your work is still on this page. Press the button again."]);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Refused(data?.errors ?? [`The server answered ${res.status}. Press the button again.`]);
  return data as T;
}
