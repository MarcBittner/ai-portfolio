import type { Answer, Recovery, Space } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The checker did not answer. Your window is still on this page.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || !data) throw new Error(data?.error ?? "The checker could not work this out.");
  return data as T;
}

export type Progress = { applied: string[]; out: string[]; clock: number };
export const getSample = () => call<Space>("/api/sample");
export const assess = (space: Space, progress?: Progress) => call<Answer>("/api/assess", { space, ...progress });
export const recover = (space: Space, applied: string[], failed: string, clock: number) =>
  call<Recovery>("/api/recover", { space, applied, failed, clock });
