/** The question was fine but nobody answered, so what is on the screen still holds. */
export class NoAnswer extends Error {}

async function ask(path: string, body?: unknown): Promise<Response> {
  let reply: Response;
  const signal = AbortSignal.timeout(70_000);
  try {
    reply = await fetch(path, body === undefined ? { signal } : {
      signal, method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new NoAnswer("The server did not answer.");
  }
  if (reply.ok) return reply;
  if (reply.status >= 500) throw new NoAnswer("The server could not answer.");
  const detail = await reply.json().then((d) => d.detail).catch(() => null);
  throw new Error(typeof detail === "string" ? detail : `The server answered ${reply.status}.`);
}

export const json = async <T,>(path: string, body?: unknown): Promise<T> => (await ask(path, body)).json();
export const text = async (path: string, body: unknown): Promise<string> => (await ask(path, body)).text();
