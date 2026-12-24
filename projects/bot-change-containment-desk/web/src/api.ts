export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: body ? { "content-type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("No hay conexión con el servidor. Tu borrador sigue guardado en este navegador.");
  }
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `El servidor respondió ${r.status}.`);
  return r.json() as Promise<T>;
}
