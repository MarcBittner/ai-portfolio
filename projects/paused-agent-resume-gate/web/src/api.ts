import { errorText } from "./view";

function workspace(): string {
  const fresh = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    const kept = localStorage.getItem("workspace") ?? fresh();
    localStorage.setItem("workspace", kept);
    return kept;
  } catch {
    return fresh();
  }
}
const id = workspace();

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "x-workspace": id, ...(body === undefined ? {} : { "content-type": "application/json" }) },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Error("The server did not answer. Check your connection and try again");
  }
  const d = await r.json().catch(() => null);
  if (r.ok && d !== null) return d as T;
  throw new Error(errorText(r.status, d?.detail));
}
