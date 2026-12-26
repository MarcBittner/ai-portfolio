export class ApiError extends Error {}

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail = (body as { detail?: unknown })?.detail;
    throw new ApiError(
      typeof detail === "string" ? detail : `The server answered ${response.status}.`,
    );
  }
  return body as T;
}

export const get = <T>(path: string) => send<T>(path);

export const post = <T>(path: string, body?: unknown, headers: Record<string, string> = {}) =>
  send<T>(path, {
    method: "POST",
    headers: body === undefined ? headers : { "content-type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
