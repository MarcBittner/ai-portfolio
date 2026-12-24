export class Refused extends Error {}

/** The server refuses more; said here first, since a browser may lose an answer that comes before the upload ends. */
const MAX_BODY = 6_000_000;

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const sent = body === undefined ? undefined : JSON.stringify(body);
  if (sent && new Blob([sent]).size > MAX_BODY) throw new Refused('The two exports together are larger than 6 MB. Cut both down to the same few targets.');
  let r: Response;
  try {
    r = await fetch(path, sent === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: sent, signal: AbortSignal.timeout(40_000) });
  } catch {
    throw new Refused('The server did not answer. Your exports are still in this page.');
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Refused(data?.error ?? 'The server gave an answer this page cannot read. Try again.');
  return data as T;
}
