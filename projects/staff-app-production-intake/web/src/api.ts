import type { Acceptance, Board, Detail, Files, Note, Rules, State } from "./types";

async function send(path: string, body?: unknown): Promise<Response> {
  const form = body instanceof FormData;
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: form ? undefined : { "content-type": "application/json" },
    body: form ? body : JSON.stringify(body),
  }).catch(() => { throw new Error("The server did not answer. Your work is kept in this browser. Try again in a moment."); });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `The request failed (${r.status})`);
  return r;
}
const json = async <T,>(path: string, body?: unknown) => (await send(path, body)).json() as Promise<T>;

export const api = {
  start: () => json<{ state: State; rules: Rules; model: boolean }>("/api/start"),
  board: (state: State) => json<Board>("/api/board", state),
  app: (state: State, app: string) => json<Detail>("/api/app", { state, app }),
  accept: (state: State, asked: Omit<Acceptance, "covers">) => json<Acceptance>("/api/accept", { state, asked }),
  readText: (text: string) => json<{ files: Files }>("/api/read-text", { text }),
  readFile: (file: File) => { const f = new FormData(); f.append("file", file); return json<{ files: Files }>("/api/read-file", f); },
  note: (state: State, app: string) => json<Note>("/api/note", { state, app }),
  record: async (state: State) => (await send("/api/record", state)).text(),
};
export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong");
