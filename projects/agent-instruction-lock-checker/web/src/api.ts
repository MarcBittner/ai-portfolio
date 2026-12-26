/** The server read the request and refused it. A server that is away throws a plain Error. */
export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The checker did not answer. Your script is kept in this browser. Try again in a moment.");
  }
  if (r.ok) return r.json() as Promise<T>;
  const said = (await r.json().catch(() => null))?.detail;
  if (typeof said === "string" && r.status < 500) throw new Refused(said);
  throw new Error(`The checker did not answer (${r.status}). Your script is kept in this browser. Try again in a moment.`);
}
