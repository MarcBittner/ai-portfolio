import type { Row, Outcome, Rehearsal } from "../server/cutover";
import type { NewApplication, OldApplication } from "../shared/model";

export type { Row, Outcome, Rehearsal };
export interface PlanReply { boot: string; rows: Row[] }
export type CustomerReply = { partner: string } & (
  | { form: "old" | "paused"; app: OldApplication }
  | { form: "new"; app: NewApplication }
);

export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly details: string[] = []) {
    super(message);
  }
}

/** The embedded form gets the visitor's workspace in its link, the desk keeps it in the browser. */
export const workspace = (() => {
  const given = new URLSearchParams(location.search).get("workspace");
  if (given) return given;
  // randomUUID needs https or localhost, getRandomValues does not.
  const fresh = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
  try {
    const kept = localStorage.getItem("workspace") ?? fresh();
    localStorage.setItem("workspace", kept);
    return kept;
  } catch {
    return fresh();
  }
})();

export async function api<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "x-workspace": workspace, "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The server could not be reached. Try again.");
  }
  const reply = await response.json().catch(() => null);
  if (!response.ok || !reply) throw new ApiError(response.status, reply?.error ?? "The server gave no usable answer. Try again.", reply?.details);
  return reply as T;
}

export const messageOf = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

/** What the embedded form tells the page around it. */
export type EmbedMessage = { source: "application-form"; type: "height"; height: number } | { source: "application-form"; type: "saved" };
