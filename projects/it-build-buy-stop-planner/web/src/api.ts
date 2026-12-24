export class Refused extends Error {}

/** Posts to the server. Throws Refused with a sentence a person can act on. */
export async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new Refused("The server did not answer. Your facts are kept. Change one or press Try again.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) throw new Refused(data?.reason ?? "The server could not work this out. Press Try again.");
  return data as T;
}
