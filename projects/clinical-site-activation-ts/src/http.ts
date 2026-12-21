export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export type Role = "coordinator" | "viewer";
const TOKENS: Record<string, Role> = { "demo-coordinator": "coordinator", "demo-viewer": "viewer" };

export function roleOf(header: string | undefined): Role {
  const m = /^Bearer (\S+)$/.exec(header ?? "");
  const role = m ? TOKENS[m[1]] : undefined;
  if (!role) throw new ApiError(401, "unauthenticated", "Send Authorization: Bearer demo-coordinator or demo-viewer");
  return role;
}

export function need(role: Role, wanted: Role): void {
  if (wanted === "coordinator" && role !== "coordinator") throw new ApiError(403, "forbidden", "This action needs the coordinator role");
}

export class Bucket {
  private tokens = new Map<string, { n: number; at: number }>();
  private burst: number;
  private perSec: number;
  constructor(burst: number, perSec: number) {
    this.burst = burst;
    this.perSec = perSec;
  }
  take(key: string, now = Date.now()): boolean {
    const b = this.tokens.get(key) ?? { n: this.burst, at: now };
    b.n = Math.min(this.burst, b.n + ((now - b.at) / 1000) * this.perSec);
    b.at = now;
    const ok = b.n >= 1;
    if (ok) b.n -= 1;
    this.tokens.delete(key);
    this.tokens.set(key, b);
    if (this.tokens.size > 5000) this.tokens.delete(this.tokens.keys().next().value as string);
    return ok;
  }
}

export class Metrics {
  private byRoute = new Map<string, number[]>();
  record(route: string, ms: number): void {
    const a = this.byRoute.get(route) ?? [];
    a.push(ms);
    if (a.length > 500) a.shift();
    this.byRoute.set(route, a);
  }
  snapshot() {
    return [...this.byRoute.entries()].map(([route, a]) => {
      const s = [...a].sort((x, y) => x - y);
      const q = (p: number) => Math.round(s[Math.min(s.length - 1, Math.floor(p * s.length))] * 100) / 100;
      return { route, count: a.length, p50_ms: q(0.5), p95_ms: q(0.95) };
    });
  }
}

export function str(v: unknown, field: string, max = 80): string {
  if (typeof v !== "string" || !v.trim() || v.length > max) throw new ApiError(400, "invalid", `${field} must be a non-empty string up to ${max} characters`);
  return v.trim();
}

export function int(v: unknown, field: string, lo: number, hi: number): number {
  const n = typeof v === "string" && /^\d+$/.test(v) ? Number(v) : v;
  if (typeof n !== "number" || !Number.isInteger(n) || n < lo || n > hi) throw new ApiError(400, "invalid", `${field} must be an integer from ${lo} to ${hi}`);
  return n;
}

export function oneOf<T extends string>(v: unknown, field: string, allowed: readonly T[]): T {
  if (typeof v !== "string" || !(allowed as readonly string[]).includes(v)) throw new ApiError(400, "invalid", `${field} must be one of ${allowed.join(", ")}`);
  return v as T;
}
