import type { Problem } from "./types";

let review: string | null = null;
export const setReview = (token: string | null) => { review = token; };

export class ApiError extends Error {
  constructor(public status: number, public problem: Problem) { super(problem.message); }
}

async function request(path: string, method: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  if (review) headers["X-Review"] = review;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let r: Response;
  try {
    r = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, { kind: "offline", message: "The server did not answer. Nothing was changed. Try again." });
  }
  if (r.ok) return r;
  const detail = (await r.json().catch(() => null))?.detail;
  if (detail && !Array.isArray(detail) && typeof detail === "object") throw new ApiError(r.status, detail);
  const first = Array.isArray(detail) ? `${detail[0].loc.at(-1)}: ${detail[0].msg}` : `The server answered ${r.status}.`;
  throw new ApiError(r.status, { kind: "invalid", message: first });
}

export const get = async <T,>(path: string): Promise<T> => (await request(path, "GET")).json();
export const send = async <T,>(path: string, body?: unknown, method = "POST"): Promise<T> =>
  (await request(path, method, body)).json();
export const text = async (path: string): Promise<string> => (await request(path, "GET")).text();

export async function download(path: string, name: string): Promise<void> {
  const blob = await (await request(path, "GET")).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
