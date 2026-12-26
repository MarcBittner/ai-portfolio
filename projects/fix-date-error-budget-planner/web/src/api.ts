/** The planner read the week and said no, as opposed to not answering. */
export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      signal,
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The planner did not answer. Your week is kept in this browser. Try again in a moment.");
  }
  if (!r.ok) {
    const said = (await r.json().catch(() => null))?.detail;
    if (r.status === 422 && typeof said === "string") throw new Refused(said);
    throw new Error(typeof said === "string" ? said : `The planner refused this (${r.status}). Try again in a moment.`);
  }
  return r.json() as Promise<T>;
}
