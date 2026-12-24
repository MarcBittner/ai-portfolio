import type { Evidence } from "../shared/types.ts";

export class ApiError extends Error {
  readonly detail: Record<string, unknown>;
  constructor(message: string, detail: Record<string, unknown>) {
    super(message);
    this.detail = detail;
  }
}

export interface Reply {
  board: Evidence;
  sql?: Record<string, string>;
  moved?: string[];
  refused?: { couple: string; reason: string }[];
  weddings?: string[];
}

export async function call(path: string, body?: unknown): Promise<Reply> {
  let response: Response;
  try {
    response = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server did not answer. Nothing was changed. Try again.", {});
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new ApiError(data?.error ?? `The server answered ${response.status}. Try again.`, data ?? {});
  return data;
}
