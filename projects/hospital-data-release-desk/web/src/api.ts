import type { Problem } from "./types";

export class ApiError extends Error {
  constructor(public problem: Problem, public retry: boolean) { super(problem.message); }
}

/** 409 is an answer here (the release was refused), so it is returned like a success. */
export async function call<T>(path: string, body?: unknown): Promise<T> {
  let got: Response;
  try {
    got = await fetch(`/api/${path}`, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError({ where: "connection", message: "the server did not answer. Your work is still on this page" }, true);
  }
  const data = await got.json().catch(() => null);
  if (got.ok || got.status === 409) return data as T;
  if (data?.where) throw new ApiError(data, false);
  throw new ApiError({ where: "server", message: `answered ${got.status}. Your work is still on this page` }, true);
}
