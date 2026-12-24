import type { Build, Change, Report, Result, Workspace } from "./types";

async function ask(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your work is kept in this browser. Try again.");
  }
  if (!r.ok) {
    const detail = await r.json().then((d) => d.detail, () => null);
    throw new Error(typeof detail === "string" ? detail : `The server answered ${r.status}. Try again.`);
  }
  return r;
}

export const getSample = async (): Promise<{ workspace: Workspace; builds: Build[] }> => (await ask("/api/sample")).json();
export const runAll = async (ws: Workspace): Promise<Result> => (await ask("/api/run", ws)).json();
export const strengthen = async (workspace: Workspace, requirement: string, test?: string): Promise<Change> =>
  (await ask("/api/strengthen", { workspace, requirement, test: test ?? null })).json();
export const defect = async (workspace: Workspace, test: string): Promise<Report> =>
  (await ask("/api/defect", { workspace, test })).json();
export const download = async (name: "matrix.csv" | "junit.xml", ws: Workspace): Promise<Blob> =>
  (await ask(`/api/export/${name}`, ws)).blob();
