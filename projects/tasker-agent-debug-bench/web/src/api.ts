import type { Answers, Build, Case, Memo, ReadAnswer, ReaderKind, Reads, Released, Repair, RunResult, Sample } from "./types";

export function visitor(): string {
  try {
    const id = localStorage.getItem("visitor") ?? Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem("visitor", id);
    return id;
  } catch {
    return "";
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: "POST", body: JSON.stringify(body), headers: { "content-type": "application/json", "x-visitor-id": visitor() },
    });
  } catch {
    throw new Error("The server did not answer. Your draft is kept in this browser; try again.");
  }
  const data = await r.json().catch(() => null);
  if (r.ok) return data as T;
  const detail = data?.detail;
  if (typeof detail === "string") throw new Error(detail);
  if (Array.isArray(detail) && detail[0]) {
    const where = (detail[0].loc ?? []).slice(1).join(" ");
    throw new Error(`Not accepted: ${String(detail[0].msg).replace("Value error, ", "")}${where ? ` (${where})` : ""}`);
  }
  throw new Error(`The server answered ${r.status}. Try again.`);
}

export interface Bench { base: Build; draft: Build; cases: Case[]; reader: ReaderKind }

export const getSample = () => call<Sample>("sample");
export const run = (b: Bench) => call<RunResult>("run", b);
export const repairs = (b: Bench, case_id: string) => call<{ repairs: Repair[] }>("repairs", { ...b, case_id });
export const release = (b: Bench, latest: string) => call<Released>("release", { ...b, latest });
export const preview = (build: Build, memo: Memo, reader: ReaderKind) =>
  call<{ steps: Answers; reads: Reads | null }>("preview", { build, memo, reader });
export const confirm = (build: Build, memo: Memo, read: ReadAnswer, due: string | null, lead: string | null) =>
  call<Case>("confirm", { build, memo, read, due, lead });
