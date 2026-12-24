export class Refused extends Error {
  constructor(readonly errors: string[], readonly status = 0) {
    super(errors.join(" "));
  }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      signal: AbortSignal.timeout(30_000),
      ...(body === undefined ? {} : {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      }),
    });
  } catch {
    throw new Refused(["The server did not answer. Your work is kept in this browser. Try again, or reload the page."]);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Refused(data?.errors ?? [`The server answered ${res.status}. Press the button again.`], res.status);
  return data as T;
}
