export type Field = { value: string; quote: string; rejected?: string };
export type Fields = Record<string, Field>;
export type Doc = {
  id: string; kind: string; text: string; fields: Fields; reader: string; status: string; auth_id: string | null;
  problems: string[]; overrides: Record<string, { value: string; was: string; reason: string }>;
};
export type State = {
  plan: string; ready: boolean; version: string; docs: Doc[]; log: string[]; labels: Record<string, string>;
  gate: { label: string; ok: boolean; detail: string; tab: string }[];
  mapping: Record<string, string>; choices: Record<string, string[]>;
  deliveries: { doc: string; code: number; request: unknown; reply: unknown }[];
  requirements: { need: string; met: boolean; answer: string }[];
};
export type Score = {
  version: string; note: string; documents: number; accuracy: number; fields: Record<string, number>;
  misses: { doc: string; field: string; read: string; expected: string }[];
};
export type TestRun = { current: Score; candidate: Score; blocked: string[] };

export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ detail: "The desk did not answer. Try again in a moment." }));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work.");
  return data as T;
}
