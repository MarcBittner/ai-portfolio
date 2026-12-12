export type Event = { actor: string; action: string; detail: string; at: string };
export type Study = {
  ref: string;
  patient: string;
  study: string;
  referring: string;
  flag: string;
  flag_text: string;
  finding: string;
  confidence: number;
  quality: number;
  note: string;
  status: "open" | "published" | "waiting";
  outcome: string;
  events: Event[];
};
export type Fix = {
  action: string;
  title: string;
  audience: string;
  evidence: string[];
  needs_reason: boolean;
  allowed: boolean;
};
export type Draft = {
  text: string;
  source: string;
  rejected: null | { text: string; problems: string[]; model: string };
};
export type Worked = { fix: Fix; draft: Draft; study: Study };
export type Practice = { slug: string; name: string };
export type EvalReport = {
  gate: "pass" | "fail";
  groups: { group: string; passed: number; total: number }[];
  rows: { group: string; case: string; want: string; got: string; ok: boolean }[];
};

export class ApiError extends Error {
  constructor(message: string, public problems: string[] = []) {
    super(message);
  }
}

export async function call<T>(path: string, practice: string, body?: object): Promise<T> {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "X-Practice": practice, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error ?? `request failed (${res.status})`, data.problems ?? []);
  return data as T;
}
