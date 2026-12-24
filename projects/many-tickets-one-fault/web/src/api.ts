import type { Change, Files, Problem, Rehearsal, Report } from "./types";

export class ApiError extends Error {
  constructor(message: string, readonly problems: Problem[] = []) {
    super(message);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body ? {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    } : undefined);
  } catch {
    throw new ApiError("The server did not answer. Your files are still here. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new ApiError(data?.detail ?? `The server answered with an error (${r.status}).`, data?.problems);
  return data;
}

export const sample = () => call<{ files: Files }>("/api/sample").then((r) => r.files);
export const triage = (files: Files, changes: Change[]) => call<Report>("/api/triage", { files, changes });
export const rehearse = (files: Files, changes: Change[], proposal: Change) =>
  call<Rehearsal>("/api/rehearse", { files, changes, proposal });
export const apply = (files: Files, changes: Change[], proposal: Change) =>
  call<Report>("/api/apply", { files, changes, proposal });
