import type { Desk, Refusal, Result, Rule, Start, Tightened } from "./types";

export class ApiError extends Error {
  constructor(public refusal: Refusal, public status: number) {
    super(refusal.message);
  }
}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError({ message: "The server did not answer. Your desk is safe in this browser." }, 0);
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) {
    throw new ApiError(data?.message ? data : { message: "The server could not do this. Try again in a moment." }, reply.status);
  }
  return data;
}

const send = (desk: Desk) => ({ settings: desk.settings, rules: desk.rules, csv: desk.csv });

export const start = () => call<Start>("/api/start");
export const assess = (desk: Desk, signal?: AbortSignal) => call<Result>("/api/assess", send(desk), signal);
export const tighten = (desk: Desk, id: string) => call<Tightened>("/api/tighten", { ...send(desk), rule_id: id });
export const signOff = (desk: Desk, id: string, level: string) =>
  call<{ running: Rule["running"]; note: string }>("/api/sign-off", { ...send(desk), rule_id: id, level });
