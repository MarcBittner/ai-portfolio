import { USERS, issue, verify, type Claims } from "./auth";
import { KINDS, SECURITY_LIMIT, mayTransition, validateNew, type Case, type Status } from "./cases";

export interface Req { method: string; path: string; query: Record<string, string>; headers: Record<string, string | undefined>; body: unknown }
export interface Res { status: number; body: unknown }
export interface TraceEntry { at: number; method: string; path: string; status: number; ms: number; user: string; note?: string }

const ok = (body: unknown, status = 200): Res => ({ status, body });
const fail = (status: number, error: string): Res => ({ status, body: { error } });

function seedCases(): Case[] {
  const mk = (n: number, kind: Case["kind"], employee: string, amount: number, note: string, status: Status): Case => ({
    id: `C-${1000 + n}`, kind, employee, amount, note, status, createdBy: "ana.clerk",
    history: [{ at: Date.UTC(2026, 11, 1 + n), by: "ana.clerk", to: "submitted", why: "created" }],
  });
  return [
    mk(1, "housing_allowance", "E1042", 420, "Moved to a new duty station; lease attached.", "submitted"),
    mk(2, "retro_pay", "E2210", 8750, "Three months of missed step increase.", "in_review"),
    mk(3, "direct_deposit_change", "E3307", 0, "New bank, employee called in.", "in_review"),
    mk(4, "pay_correction", "E1188", 96, "Overtime hours entered twice.", "submitted"),
  ];
}

export class Desk {
  cases = new Map<string, Case>();
  idem = new Map<string, { hash: string; res: Res }>();
  trace: TraceEntry[] = [];
  private seq = 1100;

  constructor(private now: () => number = Date.now) {
    for (const c of seedCases()) this.cases.set(c.id, c);
  }

  handle(req: Req): Res {
    const t0 = this.now();
    let who: Claims | undefined;
    let res: Res;
    try {
      who = verify(req.headers.authorization, t0);
      res = this.route(req, who);
    } catch (e) {
      res = fail(400, (e as Error).message);
    }
    if (req.path !== "/health") {
      const err = (res.body as { error?: string } | null)?.error;
      this.trace.unshift({ at: t0, method: req.method, path: req.path, status: res.status, ms: this.now() - t0, user: who?.sub ?? "anonymous", note: err });
      this.trace.length = Math.min(this.trace.length, 40);
    }
    return res;
  }

  private route(req: Req, who: Claims | undefined): Res {
    const { method, path } = req;
    if (method === "GET" && path === "/health") return ok({ status: "ok" });
    if (method === "GET" && path === "/api/users") return ok(Object.entries(USERS).map(([id, u]) => ({ id, ...u })));
    if (method === "POST" && path === "/api/token") {
      const sub = String((req.body as { user?: unknown } | null)?.user ?? "");
      const token = issue(sub, this.now());
      return token ? ok({ token, user: USERS[sub], expiresInSec: 900 }) : fail(401, "unknown user");
    }
    if (!path.startsWith("/api/")) return fail(404, "not found");
    if (!who) return fail(401, "missing or expired token");

    if (method === "GET" && path === "/api/meta") return ok({ kinds: KINDS, securityLimit: SECURITY_LIMIT, me: who });
    if (method === "GET" && path === "/api/trace") return ok(this.trace);
    if (method === "GET" && path === "/api/cases") {
      const want = req.query.status;
      const list = [...this.cases.values()].filter((c) => !want || c.status === want).sort((a, b) => a.id.localeCompare(b.id));
      return ok(list);
    }
    if (method === "POST" && path === "/api/cases") return this.create(req, who);

    const m = /^\/api\/cases\/([\w-]+)(\/transition)?$/.exec(path);
    if (m) {
      const c = this.cases.get(m[1]);
      if (!c) return fail(404, "no such case");
      if (method === "GET" && !m[2]) return ok(c);
      if (method === "POST" && m[2]) {
        const b = (req.body ?? {}) as { to?: string; why?: string };
        const to = b.to as Status;
        const d = mayTransition(c, to, who);
        if (!d.ok) return fail(d.status ?? 400, d.error ?? "not allowed");
        c.status = to;
        c.history.push({ at: this.now(), by: who.sub, to, why: String(b.why ?? "").slice(0, 200) });
        return ok(c);
      }
    }
    return fail(404, "not found");
  }

  private create(req: Req, who: Claims): Res {
    if (!who.groups.includes("clerk")) return fail(403, "only clerks open cases");
    const v = validateNew((req.body ?? {}) as Record<string, unknown>);
    if (!v.ok) return fail(422, v.error);
    const key = req.headers["idempotency-key"];
    const hash = JSON.stringify(v.value);
    if (key) {
      const prior = this.idem.get(`${who.sub}:${key}`);
      if (prior) return prior.hash === hash ? { status: 200, body: { ...(prior.res.body as object), replayed: true } } : fail(422, "Idempotency-Key was used with a different request");
    }
    const c: Case = { id: `C-${++this.seq}`, ...v.value, status: "submitted", createdBy: who.sub, history: [{ at: this.now(), by: who.sub, to: "submitted", why: "created" }] };
    this.cases.set(c.id, c);
    const res = ok(c, 201);
    if (key) this.idem.set(`${who.sub}:${key}`, { hash, res });
    return res;
  }
}
