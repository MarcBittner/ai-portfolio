import type { Case, Problem } from "./types";

export class ApiError extends Error {
  constructor(message: string, public status: number, public problems: Problem[] = []) { super(message); }
}

async function call(path: string, body?: object): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body && { signal: AbortSignal.timeout(60_000), method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new ApiError("The server did not answer. Your decisions are kept in this browser. Try again in a moment.", 0);
  }
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new ApiError(typeof d.detail === "string" ? d.detail : `The server answered ${r.status}.`, r.status, d.problems);
  }
  return r;
}

export const getJson = async <T,>(path: string): Promise<T> => (await call(path)).json();
export const post = async <T,>(path: string, c: Case, action?: object): Promise<T> =>
  (await call(path, { case: c, action: action ?? {} })).json();
export const postText = async (path: string, c: Case): Promise<string> => (await call(path, { case: c })).text();

export function save(name: string, text: string, type = "text/plain") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
