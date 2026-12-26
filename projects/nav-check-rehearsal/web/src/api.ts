import type { Answers, DraftResult, Files, Pack, Result, Sample } from "./types";

export interface Work {
  requirement: string; check: string; baseline: string; files: Files; budget: number; answers: Answers;
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Error("The server did not answer. Your work is still on this page. Try again.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) throw new Error(data?.error ?? "The server gave no usable answer. Try again.");
  return data as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const postDraft = (requirement: string, files: Files) => call<DraftResult>("/api/draft", { requirement, files });
export const postReplay = (w: Work) => call<Result>("/api/replay", w);
export const postPack = (w: Work) => call<Pack>("/api/pack", w);
