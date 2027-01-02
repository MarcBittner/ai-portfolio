import type { Matter, Paper, Session, Totals } from "./types";

async function call<T>(url: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const answer = await fetch(url, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "That did not work. Try again.");
  return data as T;
}

const at = (s: Session) => `/api/matters/${s.matter_id}`;

export const api = {
  session: () => call<Session>("/api/session"),
  switchFirm: () => call<Session>("/api/session/switch", undefined, "POST"),
  reset: () => call<Session>("/api/reset", undefined, "POST"),
  totals: () => call<Totals>("/api/bundles"),
  matter: (s: Session) => call<Matter>(at(s)),
  find: (s: Session) => call<Matter>(`${at(s)}/read`, undefined, "POST"),
  arrive: (s: Session, next: string) => call<Matter>(`${at(s)}/papers`, { next }),
  approve: (s: Session, approvals: { line_id: string; fingerprint: string; day?: string }[]) =>
    call<Matter>(`${at(s)}/approvals`, { approvals }),
  paper: (s: Session, id: string) => call<Paper>(`${at(s)}/papers/${id}`),
};
