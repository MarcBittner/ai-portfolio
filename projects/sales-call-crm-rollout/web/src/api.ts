async function read<T>(r: Response): Promise<T> {
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "The server could not answer. Try again in a moment.");
  return body as T;
}

const offline = (e: unknown): never => {
  if (e instanceof TypeError) throw new Error("The server cannot be reached. Try again in a moment.");
  throw e;
};

export const get = <T,>(path: string) => fetch(path).then(read<T>).catch(offline);
export const post = <T,>(path: string, body: unknown, signal?: AbortSignal) =>
  fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal })
    .then(read<T>).catch(offline);
