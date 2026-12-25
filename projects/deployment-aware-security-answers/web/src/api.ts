// Each tab works on its own copy of the sample, so two visitors do not disturb each other.
function deskId(): string {
  const fresh = Array.from(crypto.getRandomValues(new Uint32Array(3)), (x) => x.toString(36)).join("");
  try {
    const known = sessionStorage.getItem("desk") ?? fresh;
    sessionStorage.setItem("desk", known);
    return known;
  } catch {
    return fresh;
  }
}
const desk = deskId();

export async function call<T>(path: string, method: "GET" | "POST" = "GET", body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      method,
      headers: { "x-desk": desk, ...(body ? { "content-type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(40_000),
    });
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : "The server could not do this. Try again in a moment.");
  }
  return data as T;
}
