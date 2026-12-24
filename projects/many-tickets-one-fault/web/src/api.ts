import type { Change, Files, Problem, Rehearsal, Report } from "./types";

export class ApiError extends Error {
  constructor(message: string, readonly problems: Problem[] = [], readonly refused = false) {
    super(message);
  }
}

const NO_ANSWER = "The server did not answer. Your files are still here. Try again.";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      signal: AbortSignal.timeout(60_000),
      ...(body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new ApiError(NO_ANSWER);
  }
  if (r.status >= 500) throw new ApiError(NO_ANSWER);
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new ApiError(data?.detail ?? `The server answered with an error (${r.status}).`, data?.problems, [409, 413, 422].includes(r.status));
  return data;
}

export const sample = () => call<{ files: Files }>("/api/sample").then((r) => r.files);
export const triage = (files: Files, changes: Change[]) => call<Report>("/api/triage", { files, changes });
export const rehearse = (files: Files, changes: Change[], proposal: Change) =>
  call<Rehearsal>("/api/rehearse", { files, changes, proposal });
export const apply = (files: Files, changes: Change[], proposal: Change) =>
  call<Report>("/api/apply", { files, changes, proposal });
