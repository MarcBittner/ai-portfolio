import type { Answer, Best, Work } from "./types";

export class Refused extends Error {
  constructor(public errors: string[], public down = false) {
    super(errors[0]);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The server did not answer. Your data is still here; try again in a moment."], true);
  }
  const json = await res.json().catch(() => null);
  if (!res.ok || json === null) throw new Refused(json?.errors ?? [`The server answered ${res.status}. Try again in a moment.`], res.status >= 500);
  return json as T;
}

export const getSample = () => call<Work>("/api/sample");
export const replay = (w: Work) => call<Answer>("/api/replay", w);
export const findBest = ({ tables, rule }: Work) => call<Best>("/api/best", { tables, rule });
