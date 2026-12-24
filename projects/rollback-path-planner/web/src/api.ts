async function ask(path: string, body?: unknown): Promise<Response> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Try again in a few seconds.");
  }
  if (reply.ok) return reply;
  const detail = await reply.json().then((d) => d.detail).catch(() => null);
  throw new Error(typeof detail === "string" ? detail : `The server answered ${reply.status}.`);
}

export const json = async <T,>(path: string, body?: unknown): Promise<T> => (await ask(path, body)).json();
export const text = async (path: string, body: unknown): Promise<string> => (await ask(path, body)).text();
