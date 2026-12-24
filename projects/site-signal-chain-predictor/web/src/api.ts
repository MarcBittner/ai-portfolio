const PATIENCE_MS = 45_000;

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: body ? { "content-type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(PATIENCE_MS),
    });
  } catch {
    throw new Error("The server did not answer. Wait a moment and try again.");
  }
  const answer = await r.json().catch(() => null);
  if (r.ok && answer) return answer as T;
  throw new Error(typeof answer?.detail === "string" ? answer.detail : "That did not work. Wait a moment and try again.");
}
