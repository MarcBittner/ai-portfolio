export type Totals = {
  requests: number; delivered: number; wrong_patient: number; missed: number; duplicates: number;
  lost: number; extra_fields: number; exposed: number; no_consent: number; safe: boolean;
};
export type Row = {
  request_id: string; patient: string; outcome: string; note: string; attempts: number; wrong_patient: boolean;
  extra_fields: string[]; exposed: string[]; payload: Record<string, unknown> | null;
};
export type Run = {
  pod: string; shared: boolean; rows: Row[]; totals: Totals; audit_verified: boolean;
  audit: { seq: number; request_id: string; stage: string; detail: string; hash: string }[];
};
export type Pod = {
  key: string; name: string; serves: string; purpose: string; mapping: Record<string, string>;
  date_format: string; sends_purpose: boolean; allowed: string[];
};
export type Change = { key: string; title: string; why: string };
export type Impact = Change & {
  pods: { key: string; name: string; broken: number; requests: number; unlinked: number; reason: string; work: string }[];
  ship_first: string[]; fix_first: string[];
};

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} answered ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  pods: () => get<Pod[]>("/api/pods"),
  run: (key: string, shared: boolean) => get<Run>(`/api/pods/${key}/run?shared=${shared}`),
  changes: () => get<Change[]>("/api/changes"),
  impact: (key: string) => get<Impact>(`/api/changes/${key}/impact`),
};
