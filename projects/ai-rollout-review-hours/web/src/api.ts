import type { Decision, Note, Plan, Review } from "./types";

export class Refused extends Error {
  constructor(public problems: string[]) { super(problems.join(". ")); }
}

async function send<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      signal: AbortSignal.timeout(60_000), method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused(["The server did not answer. Your entries are kept in this browser; please try again"]);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.problems ?? [`The server answered with an error (${r.status})`]);
  return data as T;
}

const question = (p: Plan) => ({ ...(p.files ?? {}), scopes: p.scopes, rules: p.rules, loans: p.loans });

export const review = (p: Plan) => send<Review>("review", question(p));
export const suggest = (p: Plan) => send<Review>("loans/suggest", { ...question(p), loans: [] });
export const writeNote = (p: Plan, decisions: Record<string, Decision>) => send<Note>("note", { ...question(p), decisions });
export const sampleFiles = () => send<{ changes_csv: string; reviewers_csv: string }>("sample");
