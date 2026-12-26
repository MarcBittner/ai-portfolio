import type { Checked, Piece } from "../server/check.js";
import type { State } from "../server/store.js";

export type { Checked, Piece, State };
export type Preview = Checked & { source: string; answer: string };
export type Saved = State["comments"][number]["pieces"][number];

function space(): string {
  const KEY = "comment-visitor";
  let id: string | null = null;
  try {
    id = localStorage.getItem(KEY);
    if (!id) localStorage.setItem(KEY, (id = uuid()));
  } catch {
    id = uuid();
  }
  return id;
}

export function uuid(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 15) | 64;
  b[8] = (b[8] & 63) | 128;
  return [...b].map((x, i) => ([4, 6, 8, 10].includes(i) ? "-" : "") + x.toString(16).padStart(2, "0")).join("");
}

const me = space();

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "content-type": "application/json", "x-space": me },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("The server does not answer. Check the connection and press the button again. A comment that arrived already is not counted twice.");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(r.status === 413 ? "This text is too long." : (r.status < 500 && data.message) || "The server could not do this. Press the button again.");
  return data as T;
}
