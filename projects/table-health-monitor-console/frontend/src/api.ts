import type { Detail, FeedbackSummary, Monitor, RootCause, Verdict } from "./types";

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, { headers: { "content-type": "application/json" }, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json() as Promise<T>;
}

export const api = {
  monitors: () => call<{ monitors: Monitor[]; feedback: FeedbackSummary }>("/api/monitors"),
  detail: (t: string, m: string, sensitivity?: number) =>
    call<Detail>(`/api/monitors/${t}/${m}${sensitivity === undefined ? "" : `?sensitivity=${sensitivity}`}`),
  save: (t: string, m: string, sensitivity: number) =>
    call<{ sensitivity: number }>(`/api/monitors/${t}/${m}`, { method: "PUT", body: JSON.stringify({ sensitivity }) }),
  rootCause: (id: string) => call<RootCause>(`/api/anomalies/${encodeURIComponent(id)}/root-cause`),
  feedback: (id: string, verdict: Exclude<Verdict, null>) =>
    call<{ summary: FeedbackSummary }>(`/api/anomalies/${encodeURIComponent(id)}/feedback`, {
      method: "POST",
      body: JSON.stringify({ verdict }),
    }),
  reset: () => call<{ ok: boolean }>("/api/feedback", { method: "DELETE" }),
};

export const fmt = (v: number): string =>
  Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-US") : v.toPrecision(3).replace(/\.?0+$/, "");
