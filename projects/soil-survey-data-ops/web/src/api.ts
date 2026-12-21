export interface Field { id: number; name: string; acres: number; crop: string; samples: number }
export interface Sample { id: number; x: number; y: number; depth_cm: number; organic_carbon_pct: number; ph: number; bulk_density: number; source: string }
export interface Summary {
  samples: number; acres: number; carbon_mean?: number; carbon_min?: number; carbon_max?: number;
  ph_mean?: number; bulk_density_mean?: number; carbon_stock_t_per_acre?: number; samples_per_100_acres?: number;
}
export interface NewSample { x: number; y: number; depth_cm: number; organic_carbon_pct: number; ph: number; bulk_density: number }
export interface Finding { rule: string; severity: string; line: number; code: string; problem: string; fix: string }
export interface Review {
  verdict: string; findings: Finding[];
  explanation: { text: string; tier: string; label: string; grounded: boolean };
}
export interface Ops {
  build: string; requests: number; server_errors: number; client_errors: number; mean_ms: number;
  pipeline: { name: string; tool: string; gate: string }[];
  recent: { id: string; method: string; route: string; status: number; ms: number }[];
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    const d = (body as { detail?: unknown }).detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? d.map((e: { msg: string }) => e.msg).join("; ") : `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  fields: () => call<Field[]>("/api/fields"),
  samples: (id: number) => call<Sample[]>(`/api/fields/${id}/samples`),
  summary: (id: number) => call<Summary>(`/api/fields/${id}/summary`),
  addSample: (id: number, s: NewSample) => call<Sample>(`/api/fields/${id}/samples`, json(s)),
  review: (diff: string) => call<Review>("/api/review", json({ diff })),
  ops: () => call<Ops>("/api/ops"),
};
