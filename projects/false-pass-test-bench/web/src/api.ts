import type { Build, Change, Report, Result, Workspace } from "./types";

const WAIT_MS = 45_000;

async function ask(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(WAIT_MS) } : {
      signal: AbortSignal.timeout(WAIT_MS), method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your work is kept in this browser. Try again.");
  }
  if (!r.ok) {
    const detail = await r.json().then((d) => d.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : "The server could not do this now. Your work is kept in this browser. Try again.");
  }
  return r;
}

async function json<T>(path: string, body?: unknown): Promise<T> {
  const r = await ask(path, body);
  try {
    return await r.json();
  } catch {
    throw new Error("The answer was cut off. Your work is kept in this browser. Try again.");
  }
}

export const getSample = async (): Promise<{ workspace: Workspace; builds: Build[] }> => json("/api/sample");
export const runAll = async (ws: Workspace): Promise<Result> => json("/api/run", ws);
export const strengthen = async (workspace: Workspace, requirement: string, test?: string): Promise<Change> =>
  json("/api/strengthen", { workspace, requirement, test: test ?? null });
export const defect = async (workspace: Workspace, test: string): Promise<Report> =>
  json("/api/defect", { workspace, test });
export const download = async (name: "matrix.csv" | "junit.xml", ws: Workspace): Promise<Blob> =>
  (await ask(`/api/export/${name}`, ws)).blob();
