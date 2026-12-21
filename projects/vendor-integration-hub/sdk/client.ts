export interface Subject {
  name: string;
  country: string;
  type: "business" | "person";
}

export interface CheckV2 {
  id: string;
  status: "processing" | "completed" | "needs_attention";
  results: Record<string, { decision: string; band: string; vendor: string; score: number; reasons: string[] }>;
  failed: Record<string, string>;
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  constructor(status: number, detail: string) {
    super(`${status}: ${detail}`);
    this.status = status;
    this.detail = detail;
  }
}

export interface ClientOptions {
  baseUrl: string;
  apiKey: string;
  maxRetries?: number;
  sleep?: (ms: number) => Promise<void>;
}

export class VerificationClient {
  readonly retries: { status: number; waitMs: number }[] = [];
  private readonly o: Required<ClientOptions>;

  constructor(opts: ClientOptions) {
    this.o = { maxRetries: 4, sleep: (ms) => new Promise((r) => setTimeout(r, ms)), ...opts };
  }

  private async request<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
    for (let attempt = 0; ; attempt++) {
      const res = await fetch(this.o.baseUrl + path, {
        method,
        headers: { authorization: `Bearer ${this.o.apiKey}`, "content-type": "application/json", ...headers },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      if ((res.status === 429 || res.status === 503) && attempt < this.o.maxRetries) {
        const waitMs = Number(res.headers.get("retry-after") ?? 1) * 1000;
        this.retries.push({ status: res.status, waitMs });
        await this.o.sleep(waitMs);
        continue;
      }
      const json = (await res.json()) as T & { detail?: string };
      if (!res.ok) throw new ApiError(res.status, json.detail ?? res.statusText);
      return json;
    }
  }

  createCheck(subject: Subject, kinds?: string[], idempotencyKey: string = crypto.randomUUID()): Promise<CheckV2> {
    return this.request("POST", "/api/v2/checks", { subject, kinds }, { "idempotency-key": idempotencyKey });
  }

  getCheck(id: string): Promise<CheckV2> {
    return this.request("GET", `/api/v2/checks/${id}`);
  }

  async waitFor(id: string, timeoutMs = 15_000): Promise<CheckV2> {
    const end = Date.now() + timeoutMs;
    for (;;) {
      const c = await this.getCheck(id);
      if (c.status !== "processing" || Date.now() > end) return c;
      await this.o.sleep(100);
    }
  }
}
