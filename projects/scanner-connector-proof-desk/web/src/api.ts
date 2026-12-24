export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(40_000) });
  } catch {
    throw new Refused('The server did not answer. Your exports are still in this page.');
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Refused(data?.error ?? 'The server gave an answer this page cannot read. Try again.');
  return data as T;
}
