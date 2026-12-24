import type { Placement, Replay, Review, Roadmap, Settings, Start } from "./types";

export class Refused extends Error {
  constructor(public problems: string[]) {
    super(problems.join(" "));
  }
}

async function call(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The server did not answer. Your designs are kept in this browser. Try again."]);
  }
  if (r.ok) return r;
  const detail = await r.json().catch(() => null);
  throw new Refused(detail?.problems ?? [`The server answered ${r.status}. Try again.`]);
}

const json = async <T>(path: string, body?: unknown): Promise<T> => (await call(path, body)).json();

export type Change = { add?: Placement[]; remove?: Placement[]; limits?: Record<string, number>; value_per_month?: number };

export const api = {
  start: () => json<Start>("start"),
  review: (text: string, s: Settings) => json<Review>("review", { text, ...s }),
  replay: (text: string) => json<Replay>("replay", { text }),
  edit: async (text: string, change: Change) => (await json<{ text: string }>("edit", { text, ...change })).text,
  record: async (text: string, s: Settings) => (await call("record", { text, ...s })).text(),
  roadmap: (designs: string[], horizon: number, s: Settings) => json<Roadmap>("roadmap", { designs, horizon, ...s }),
  draft: (notes: string) => json<{ text: string; source: "model" | "rules"; label: string; notices: string[] }>("draft", { notes }),
};
