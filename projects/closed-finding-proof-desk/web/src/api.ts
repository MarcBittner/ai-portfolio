import type { Note, Question, Result, Sample } from "./types";
import { problems } from "./view";

export const UNREACHABLE = "The server cannot be reached. Try again in a few seconds.";

export class Refused extends Error {
  constructor(public problems: string[]) {
    super(problems.join("; "));
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, body
      ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }
      : undefined);
  } catch {
    throw new Refused([UNREACHABLE]);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Refused(problems(data));
  return data as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const evaluate = (q: Question) => call<Result>("/api/evaluate", q);
export const writeNote = (q: Question) => call<Note>("/api/note", q);
