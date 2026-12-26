import type { Answer, Book, Evidence } from "./types";

export class Refused extends Error { constructor(public problems: string[]) { super(problems.join(" ")); } }

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your book is still here.");
  }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data as T;
  if (Array.isArray(data?.problems)) throw new Refused(data.problems as string[]);
  throw new Error("The server could not work this out. Your book is still here.");
}

export const getSample = () => call<{ book: Book; friday: { as_of: string; evidence: Evidence[] } }>("/api/sample");
export const assess = (book: Book) => call<Answer>("/api/assess", book);
export const readRegister = (text: string, book: Book) => call<{ evidence: Evidence[] }>("/api/register", { text, book });
