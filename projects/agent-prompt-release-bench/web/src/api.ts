import type { Case, Decision, Definition, Expected, Option, Outputs, Replay, Report, Request, Runner, Sample, Step, Version } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is kept in this browser. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error ?? `The server answered ${r.status}. Try again in a moment.`);
  return data as T;
}

export interface Bench { published: Definition; draft: Definition; cases: Case[]; runner: Runner }
export const getSample = () => call<Sample>("/api/sample");
export const compare = (b: Bench) => call<Report>("/api/compare", b);
export const replay = (definition: Definition, c: Case, step: Step, runner: Runner) =>
  call<Replay>("/api/replay", { definition, case: c, step, runner });
export const singleChanges = (b: Bench) => call<Option[]>("/api/single-changes", b);
export const run = (definition: Definition, request: Request) =>
  call<{ request: Request; steps: Outputs }>("/api/run", { definition, request });
export const rightAnswer = (request: Request, expected: Expected) => call<Decision>("/api/right-answer", { request, expected });
export const release = (b: Bench & { number: number; replaces: number; reason: string; kind: "release" | "rollback"; restores?: number }) =>
  call<{ report: Report; version: Version }>("/api/release", b);
