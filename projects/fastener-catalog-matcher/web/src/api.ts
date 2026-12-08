import type { Analysis, Audit, Config, EvalReport } from "./types";

async function call<T>(url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error ?? `HTTP ${r.status}`);
  return data as T;
}

export const api = {
  config: () => call<Config>("/api/config"),
  analyze: (sid: string, text: string, provider: string, simulate_bad: boolean) =>
    call<Analysis>("/api/analyze", { sid, text, provider, simulate_bad }),
  override: (sid: string, text: string, line: string, sku: string, reason: string) =>
    call<{ ok: boolean }>("/api/override", { sid, text, line, sku, reason }),
  audit: (sid: string) => call<Audit>(`/api/audit?sid=${encodeURIComponent(sid)}`),
  eval: () => call<EvalReport>("/api/eval"),
};
