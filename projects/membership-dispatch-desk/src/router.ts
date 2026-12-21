import { USERS, issue, verify, type Claims } from "./auth";
import { ACTIVE, CATEGORIES, MAX_ACTIVE, VISIT_LIMIT_HOURS, mayMove, validateNew, type Job, type Move, type Status } from "./jobs";

export interface Req { method: string; path: string; query: Record<string, string>; headers: Record<string, string | undefined>; body: unknown }
export interface Res { status: number; body: unknown }
export interface TraceEntry { at: number; method: string; path: string; status: number; ms: number; user: string; note?: string }

const ok = (body: unknown, status = 200): Res => ({ status, body });
const fail = (status: number, error: string): Res => ({ status, body: { error } });
const isHandyman = (id: string) => Boolean(USERS[id]?.groups.includes("handyman"));

function seedJobs(): Job[] {
  const mk = (n: number, category: Job["category"], member: string, address: string, note: string, status: Status, owner?: string, estimateHours?: number): Job => ({
    id: `J-${1000 + n}`, category, member, address, note, status, owner, estimateHours, createdBy: "mia.member",
    history: [{ at: Date.UTC(2026, 11, 1 + n), by: "mia.member", to: status === "needs_scoping" ? "needs_scoping" : "ready", why: "requested" }],
  });
  return [
    mk(1, "plumbing", "M2041", "14 Alder St", "Kitchen faucet drips overnight.", "ready", undefined, 1.5),
    mk(2, "other", "M2107", "902 Pine Ave #4", "Something is wrong with the wall near the bathroom, it feels soft.", "needs_scoping"),
    mk(3, "carpentry", "M2210", "77 Birch Ln", "Rebuild back deck stairs.", "ready", undefined, 6),
    mk(4, "electrical", "M2054", "31 Oak Ct", "Replace two outlets.", "assigned", "hank.handy", 1),
    mk(5, "painting", "M2301", "5 Elm Way", "Repaint hallway.", "in_progress", "hank.handy", 3),
    mk(6, "electrical", "M2388", "48 Maple Dr", "Replace smoke detector batteries.", "ready", undefined, 0.5),
  ];
}

export class Desk {
  jobs = new Map<string, Job>();
  idem = new Map<string, { hash: string; res: Res }>();
  trace: TraceEntry[] = [];
  private seq = 1100;

  constructor(private now: () => number = Date.now) {
    for (const j of seedJobs()) this.jobs.set(j.id, j);
  }

  activeFor = (h: string) => [...this.jobs.values()].filter((j) => j.owner === h && ACTIVE.includes(j.status)).length;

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
    if (method === "POST" && path === "/api/reset") {
      this.jobs = new Map(seedJobs().map((j) => [j.id, j]));
      this.idem.clear();
      this.trace = [];
      this.seq = 1100;
      return ok({ status: "reset" });
    }
    if (!path.startsWith("/api/")) return fail(404, "not found");
    if (!who) return fail(401, "missing or expired token");

    if (method === "GET" && path === "/api/meta") {
      const handymen = Object.keys(USERS).filter(isHandyman).map((id) => ({ id, name: USERS[id].name, active: this.activeFor(id) }));
      return ok({ categories: CATEGORIES, visitLimitHours: VISIT_LIMIT_HOURS, maxActive: MAX_ACTIVE, handymen, me: who });
    }
    if (method === "GET" && path === "/api/trace") return ok(this.trace);
    if (method === "GET" && path === "/api/jobs") {
      const want = req.query.status;
      const mine = who.groups.includes("handyman") && !who.groups.includes("dispatcher");
      const list = [...this.jobs.values()].filter((j) => (!want || j.status === want) && (!mine || j.owner === who.sub || j.status === "ready")).sort((a, b) => a.id.localeCompare(b.id));
      return ok(list);
    }
    if (method === "POST" && path === "/api/jobs") return this.create(req, who);

    const m = /^\/api\/jobs\/([\w-]+)(\/transition)?$/.exec(path);
    if (m) {
      const j = this.jobs.get(m[1]);
      if (!j) return fail(404, "no such job");
      if (method === "GET" && !m[2]) return ok(j);
      if (method === "POST" && m[2]) {
        const b = (req.body ?? {}) as Move;
        const d = mayMove(j, b, who, this.activeFor, isHandyman);
        if (!d.ok) return fail(d.status ?? 400, d.error ?? "not allowed");
        if (b.to === "ready") j.estimateHours = Number(b.estimateHours);
        if (b.to === "assigned") j.owner = b.handyman;
        j.status = b.to;
        j.history.push({ at: this.now(), by: who.sub, to: b.to, why: String(b.why ?? "").slice(0, 200) });
        return ok(j);
      }
    }
    return fail(404, "not found");
  }

  private create(req: Req, who: Claims): Res {
    if (!who.groups.includes("member") && !who.groups.includes("dispatcher")) return fail(403, "only members and dispatchers open jobs");
    const v = validateNew((req.body ?? {}) as Record<string, unknown>);
    if (!v.ok) return fail(422, v.error);
    const key = req.headers["idempotency-key"];
    const hash = JSON.stringify(v.value);
    if (key) {
      const prior = this.idem.get(`${who.sub}:${key}`);
      if (prior) return prior.hash === hash ? { status: 200, body: { ...(prior.res.body as object), replayed: true } } : fail(422, "Idempotency-Key was used with a different request");
    }
    const vague = v.value.category === "other" || v.value.note.length < 10;
    const status: Status = vague ? "needs_scoping" : "ready";
    const j: Job = { id: `J-${++this.seq}`, ...v.value, status, createdBy: who.sub, history: [{ at: this.now(), by: who.sub, to: status, why: vague ? "unclear request: held for scoping" : "requested" }] };
    this.jobs.set(j.id, j);
    const res = ok(j, 201);
    if (key) this.idem.set(`${who.sub}:${key}`, { hash, res });
    return res;
  }
}
