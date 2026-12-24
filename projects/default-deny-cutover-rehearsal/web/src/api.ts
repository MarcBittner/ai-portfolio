import type { Decisions, Files, Result, Script, Written } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(30000) } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000),
    });
  } catch {
    throw new Error("The server did not answer. Your files are still here: try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  return data as T;
}

export const api = {
  sample: () => call<{ files: Files }>("/api/sample"),
  rehearse: (files: Files, decisions: Decisions) => call<Result>("/api/rehearse", { files, decisions }),
  rules: (files: Files, wave: number, decisions: Decisions) => call<Written>("/api/rules", { files, wave, decisions }),
  script: (running: Files, files: Files, wave: number) => call<Script>("/api/script", { running, files, wave }),
};
