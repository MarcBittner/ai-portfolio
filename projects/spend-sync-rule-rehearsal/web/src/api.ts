import type { Book, Line, Posted, Suggestion, Summary } from "./types";

export class Refused extends Error { constructor(public problems: string[]) { super(problems.join(" ")); } }

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is still here.");
  }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data as T;
  if (Array.isArray(data?.problems)) throw new Refused(data.problems as string[]);
  throw new Error("The server could not work this out. Your work is still here.");
}

export type FileTexts = { cards: string; bookings: string; people: string; ledger: string };
export const getSample = () => call<Book>("/api/sample");
export const rehearse = (book: Book) => call<Summary>("/api/rehearse", book);
export const postEntries = (book: Book, before: Line[] | null, drop: boolean) => call<Posted>("/api/post", { book, before, drop });
export const suggest = (book: Book) => call<{ lines: Suggestion[]; note: string }>("/api/suggest", book);
export const readFiles = (book: Book, texts: FileTexts) => call<Book>("/api/files/read", { book, ...texts });
export const writeFiles = (book: Book) => call<FileTexts>("/api/files/write", book);
export const messages = (e: unknown): string[] => (e instanceof Refused ? e.problems : [(e as Error).message]);
