export type Role = "release-lead" | "policy-officer" | "campus-officer";

export class Refused extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

const tokens = new Map<string, string>();

async function token(role: Role, campus?: string, fresh = false): Promise<string> {
  const name = `${role}/${campus ?? ""}`;
  const known = tokens.get(name);
  if (known && !fresh) return known;
  const { access_token } = await read<{ access_token: string }>(await send("POST", "/api/token", { role, campus }));
  tokens.set(name, access_token);
  return access_token;
}

function send(method: string, path: string, body?: unknown, bearer?: string): Promise<Response> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (bearer) headers.Authorization = `Bearer ${bearer}`;
  return fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }).catch(() => {
    throw new Refused(0, "The app did not answer. It may be waking up, try again in a few seconds.");
  });
}

async function read<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => null);
  if (response.status === 413) throw new Refused(413, "That is more than this check takes, 1 MB at most.");
  if (!response.ok) throw new Refused(response.status, data?.message ?? `The app answered ${response.status}. Try again.`);
  return data as T;
}

export async function call<T>(method: string, path: string, body?: unknown, as?: { role: Role; campus?: string }): Promise<T> {
  if (!as) return read(await send(method, path, body));
  const first = await send(method, path, body, await token(as.role, as.campus));
  if (first.status !== 401) return read(first);
  // A token ends after 15 minutes, or with a restart of the app.
  return read(await send(method, path, body, await token(as.role, as.campus, true)));
}
