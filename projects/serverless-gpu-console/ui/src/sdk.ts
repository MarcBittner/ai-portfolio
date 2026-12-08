export interface Config { workers_min: number; workers_max: number; idle_timeout_s: number }
export interface Summary {
  jobs: number; cold_starts: number; p50_s: number; p95_s: number;
  cost: number; billed_s: number; utilization: number;
}
export interface Endpoint {
  id: string; name: string; template: string; title: string; gpu: string; note: string;
  config: Config; slo_p95_s: number; cold_start_s: number; summary: Summary;
  can_undo: boolean; timeline: { t: number; cold: boolean; total: number }[];
}
export interface Candidate { id: string; config: Config; result: Summary }
export interface Advice {
  candidates: Candidate[]; current: Candidate; meets_slo: boolean; pick: string;
  source: "model" | "code"; tier: string; label: string; rationale: string; notes: string[];
}
export interface Proposal { id: string; endpoint: string; status: string; advice: Advice }
export interface RunResult {
  id: string; status: string; delayTime: number; executionTime: number;
  coldStart: boolean; output: Record<string, string>; endpoint: Endpoint;
}
export interface AuditEntry {
  seq: number; ts: string; actor: string; action: string; name: string; source: string;
  before: Config | null; after: Config | null; answered_by?: string; reverts?: number;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export class Client {
  constructor(private base = "", public apiKey = "demo-admin-a") {}

  private async call<T>(method: string, path: string, body?: unknown): Promise<T> {
    const r = await fetch(this.base + path, {
      method,
      headers: { "content-type": "application/json", "x-api-key": this.apiKey },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new ApiError(r.status, String(data.detail ?? r.statusText));
    return data as T;
  }

  endpoints() { return this.call<Endpoint[]>("GET", "/api/endpoints"); }
  deploy(template: string, name: string, note = "") {
    return this.call<Endpoint>("POST", "/api/endpoints", { template, name, note });
  }
  get(id: string) { return this.call<Endpoint>("GET", `/api/endpoints/${id}`); }
  runSync(id: string, input: object = {}, gapS: number | null = null) {
    return this.call<RunResult>("POST", `/v2/${id}/runsync`, { input, gap_s: gapS });
  }
  advise(id: string) { return this.call<Proposal>("POST", `/api/endpoints/${id}/advise`); }
  apply(pid: string, candidate?: string) {
    return this.call<Endpoint>("POST", `/api/proposals/${pid}/apply`, { candidate });
  }
  reject(pid: string) { return this.call<{ status: string }>("POST", `/api/proposals/${pid}/reject`); }
  undo(id: string) { return this.call<Endpoint>("POST", `/api/endpoints/${id}/undo`); }
  setConfig(id: string, c: Config) {
    return this.call<Endpoint>("PUT", `/api/endpoints/${id}/config`, c);
  }
  audit() { return this.call<AuditEntry[]>("GET", "/api/audit"); }
  evaluation() { return this.call<any>("GET", "/api/eval"); }
  reset() { return this.call<unknown>("POST", "/api/reset"); }
}
