import { readable } from "./view";
import type { BootTimes, Facts, PullRequest, Rehearsal, Release } from "./types";

export interface Change {
  live: string;
  proposed: string;
  facts: Facts;
  release: Release;
  hour: number;
  next_deploy: boolean;
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(path, body === undefined ? {} : {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Try again in a few seconds.");
  }
  const data = await answer.json().catch(() => null);
  if (!answer.ok || data === null) throw new Error(data?.detail ? readable(data.detail) : `The server answered ${answer.status}.`);
  return data as T;
}

export const getSamples = () => call<{ pull_requests: PullRequest[]; release: Release }>("/api/samples");
export const rehearse = (change: Change) => call<Rehearsal>("/api/rehearse", change);
export const applyFix = (change: Change, only?: string) =>
  call<{ proposed: string }>("/api/fix", { ...change, only: only ?? null });
export const readBootLog = (text: string) => call<BootTimes>("/api/boot-log", { text });
