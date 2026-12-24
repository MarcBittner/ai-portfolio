export type Inputs = { icacls: string; groups: string; people: string; shares: string; files: string };
export type Mode = "copy" | "groups";
export type Decision = "limit" | "keep";
export type Setup = { inputs: Inputs; mode: Mode; decisions: Record<string, Decision> };
export type Person = { login: string; name: string; role: string };
export type Grant = { who: string; level: string; new: boolean; people: number };
export type Folder = {
  path: string; depth: number; unique: boolean; wide: boolean; editors: number; today: string; target: string; after: string;
  labels: string[]; files: number; grants: Grant[];
};
export type Blocker =
  | { kind: "more" | "less"; folder: string; people: number; opened: number; person: string; confidential: boolean }
  | { kind: "decide"; folder: string; people: number; editors: number; files: string[] }
  | { kind: "unknown"; folder: string; who: string }
  | { kind: "member"; folder: string; who: string; group: string }
  | { kind: "file"; folder: string };
export type Report = {
  mode: Mode; go: boolean; opened: number; lost: number; blockers: Blocker[]; notes: string[]; listed: number; total: number; people: Person[]; folders: Folder[];
};
export type Why = { folder: string; login: string; name: string; today: string[]; after: string[] };
export type Answer = { by: "model" | "rules" | "search"; label: string; reason: string; text: string; sources: string[] };
export type Pick = { folder: string; login: string };

export const LETTER = ["", "R", "C", "F"];
export const LEVEL = ["Cannot open", "Read", "Contribute", "Full Control"];
export const last = (path: string) => path.split("\\").pop() || path;

export type Cell = { now: number; then: number; kind: "more" | "less" | "closed" | "same" };
/** A cell compares the move with what the owner wants, which is today's access unless the owner closed the folder. */
export function cell(f: Folder, i: number): Cell {
  const now = Number(f.today[i]), want = Number(f.target[i]), then = Number(f.after[i]);
  return { now, then, kind: then > want ? "more" : then < want ? "less" : then < now ? "closed" : "same" };
}

/** On a long share only the folders with something to see are drawn. */
export function rows(folders: Folder[], limit = 100): Folder[] {
  if (folders.length <= limit) return folders;
  const busy = folders.filter((f) => f.wide || f.today !== f.after);
  return (busy.length ? busy : folders).slice(0, limit);
}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? { signal } : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server cannot be reached. Your input is still here.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}.`);
  return data as T;
}
