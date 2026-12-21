import type { Desk } from "./types";

const DESK = `{
  facts { id key label currentValue }
  suggestions(status: "pending") {
    id lessonId lessonTitle courseTitle kind factLabel foundValue newValue before draft
    draftSource draftLabel status
  }
  courses { id title pending lessons { id kind title body pending } }
  audit { id action lessonTitle note }
  jobs { id kind status result }
}`;

async function gql<T>(query: string): Promise<T> {
  const r = await fetch("/graphql", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ query }),
  });
  const body = await r.json();
  if (body.errors) throw new Error(body.errors[0].message);
  return body.data as T;
}

async function send(path: string, method: string, body?: unknown): Promise<any> {
  const r = await fetch(path, {
    method,
    headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error ?? `request failed (${r.status})`);
  return data;
}

export const loadDesk = () => gql<Desk>(DESK);
export const runScan = () => send("/api/scan", "POST");
export const setFact = (id: number, value: string) => send(`/api/facts/${id}`, "PUT", { value });
export const polish = (id: number) => send(`/api/suggestions/${id}/polish`, "POST");
export const resetDemo = () => send("/api/reset", "POST");

export async function decide(id: number, approve: boolean): Promise<void> {
  const d = await gql<{ decide: { ok: boolean; error: string } }>(
    `mutation { decide(id: ${id}, approve: ${approve}) { ok error } }`,
  );
  if (!d.decide.ok) throw new Error(d.decide.error);
}
