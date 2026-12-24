import type { Queue, Reading, Reply, Sample, Settings, TrainingRequest } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is still on this page. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  return data as T;
}

export const api = {
  sample: () => call<Sample>("/api/sample"),
  queue: (requests: TrainingRequest[], settings: Settings) => call<Queue>("/api/queue", { requests, settings }),
  notes: (notes: string) => call<Reading>("/api/notes", { notes }),
  checks: (csv: string, sheet: string) => call<{ csv: string }>("/api/checks", { csv, sheet }),
  reply: (request: TrainingRequest, settings: Settings) => call<Reply>("/api/reply", { request, settings }),
};
