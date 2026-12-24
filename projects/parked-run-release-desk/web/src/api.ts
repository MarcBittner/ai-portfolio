import type { Files, Fix, Report } from "./types";
import { readFiles } from "./view";

export type Source = { sample: "production" | "staging" } | { files: Files };

async function reach(path: string, more: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(path, { ...more, signal: AbortSignal.timeout(30_000) });
  } catch {
    throw new Error("The server cannot be reached or takes too long. It may be starting. Try again in a few seconds.");
  }
}

async function answer(response: Response): Promise<unknown> {
  const body = await response.json().catch(() => null);
  if (response.ok) return body;
  const said = (body as { error?: string } | null)?.error;
  throw new Error(said ?? `The server answered ${response.status}. Try again in a moment.`);
}

export async function check(source: Source, window: string | null, fixes: Fix[], advise: boolean): Promise<Report> {
  const input = "files" in source ? readFiles(source.files) : source;
  const response = await reach("/api/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...input, window, fixes, advise }),
  });
  return (await answer(response)) as Report;
}

export async function sampleFiles(): Promise<Files> {
  const load = async (part: string) => {
    const response = await reach(`/api/samples/production/${part}`);
    if (!response.ok) throw new Error(`The sample ${part} file could not be loaded.`);
    return response.text();
  };
  const [plan, contracts, runs] = await Promise.all(["plan", "contracts", "runs"].map(load));
  return { plan, contracts, runs };
}
