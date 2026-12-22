export type Clock = { days_left: number; state: "ok" | "soon" | "overdue" | "done" };
export type Row = { id: number; patient: string; requester: string; requester_type: string; purpose: string; due: string; status: string; clock: Clock };
export type Queue = { rows: Row[]; next: string | null; counts: { open: number; overdue: number; soon: number; released: number } };
export type Doc = { id: number; title: string; source: string; kind: string; service_date: string; pages: number; withheld: string };
export type Chart = { id: number; source: string; mrn: string; name: string; dob: string; address: string; score: number; why: string[] };
export type Detail = Row & {
  dob: string; letter: string; received: string; scope_types: string[]; scope_from: string; scope_to: string;
  chart_id: number | null; checks: { name: string; ok: boolean; detail: string }[]; candidates: Chart[];
  documents: Doc[]; included: number; blockers: string[]; audit: { at: string; event: string }[];
  package: { pages: number; included: { title: string }[]; withheld: { title: string }[] } | null;
};
export type Reading = { record_types: string[]; from: string | null; to: string | null; special: string[]; source: string; dropped: string[]; differs: string[] };

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${res.status})`);
  return data as T;
}
