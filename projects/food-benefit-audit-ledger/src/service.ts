import { createHash } from "node:crypto";
import { Ledger, type AuthStatus, type LedgerEvent } from "./ledger.ts";
import { Queue } from "./queue.ts";

export interface Authorization {
  id: string;
  memberToken: string;
  plan: "medicaid-mco" | "medicare-advantage" | "commercial";
  condition: string;
  mealsApproved: number;
  status: AuthStatus;
  delivered: number;
  vendor?: string;
}

export interface Job {
  dedupeId: string;
  kind: "place_order" | "record_delivery";
  authId: string;
  vendor?: string;
  meals?: number;
}

export interface Clock {
  now(): number;
}

const MAX_MEALS: Record<Authorization["plan"], number> = { "medicaid-mco": 84, "medicare-advantage": 56, commercial: 28 };
const VENDORS = ["Harvest Table Kitchens", "Greenline Meals", "Corner Pantry Co-op"];

export class AuthService {
  readonly ledger = new Ledger();
  readonly auths = new Map<string, Authorization>();
  readonly queue: Queue<Job>;
  private readonly idem = new Map<string, { fingerprint: string; result: Authorization }>();
  private readonly applied = new Set<string>();
  private nextAuth = 1;

  readonly clock: Clock;

  constructor(clock: Clock = { now: () => Date.now() }) {
    this.clock = clock;
    this.queue = new Queue<Job>({ visibilityMs: 30_000, maxReceives: 3, now: () => clock.now() });
  }

  static token(memberName: string): string {
    return "mbr_" + createHash("sha256").update("salt:" + memberName.trim().toLowerCase()).digest("hex").slice(0, 10);
  }

  request(input: { idempotencyKey: string; memberName: string; plan: Authorization["plan"]; condition: string; meals: number; actor: string }):
    | { ok: true; replayed: boolean; auth: Authorization }
    | { ok: false; error: string } {
    if (!input.idempotencyKey) return { ok: false, error: "Idempotency-Key header is required" };
    const fingerprint = JSON.stringify([input.memberName, input.plan, input.condition, input.meals]);
    const seen = this.idem.get(input.idempotencyKey);
    if (seen) {
      if (seen.fingerprint !== fingerprint) return { ok: false, error: "Idempotency-Key was already used with a different request" };
      return { ok: true, replayed: true, auth: seen.result };
    }
    if (!(input.plan in MAX_MEALS)) return { ok: false, error: "unknown plan" };
    if (!Number.isInteger(input.meals) || input.meals < 1) return { ok: false, error: "meals must be a positive whole number" };
    if (!input.memberName.trim() || !input.condition.trim()) return { ok: false, error: "member and clinical condition are required" };
    const auth: Authorization = {
      id: `AUTH-${String(this.nextAuth++).padStart(4, "0")}`,
      memberToken: AuthService.token(input.memberName),
      plan: input.plan,
      condition: input.condition.trim(),
      mealsApproved: 0,
      status: "requested",
      delivered: 0,
    };
    this.auths.set(auth.id, auth);
    this.ledger.append(auth.id, "requested", input.actor, { member: auth.memberToken, plan: auth.plan, condition: auth.condition, mealsRequested: input.meals }, this.iso());
    this.idem.set(input.idempotencyKey, { fingerprint, result: auth });
    this.decide(auth, input.meals);
    return { ok: true, replayed: false, auth };
  }

  private decide(auth: Authorization, requested: number): void {
    const cap = MAX_MEALS[auth.plan];
    if (requested > cap * 2) {
      auth.status = "denied";
      this.ledger.append(auth.id, "denied", "policy-engine", { reason: `request exceeds twice the ${auth.plan} cap of ${cap} meals`, cap }, this.iso());
      return;
    }
    auth.mealsApproved = Math.min(requested, cap);
    auth.status = "approved";
    auth.vendor = VENDORS[Number(auth.id.slice(-4)) % VENDORS.length];
    this.ledger.append(auth.id, "approved", "policy-engine", { meals: auth.mealsApproved, cap, trimmed: requested > cap ? 1 : 0, vendor: auth.vendor }, this.iso());
    this.queue.send({ dedupeId: `order:${auth.id}`, kind: "place_order", authId: auth.id, vendor: auth.vendor, meals: auth.mealsApproved });
  }

  vendorDelivery(authId: string, meals: number, dedupeId: string): { queued: boolean } {
    const before = this.queue.depth().waiting;
    this.queue.send({ dedupeId, kind: "record_delivery", authId, meals }, dedupeId);
    return { queued: this.queue.depth().waiting > before };
  }

  processOne(opts: { crashAfterApply?: boolean } = {}): { processed: boolean; detail: string } {
    const m = this.queue.receive();
    if (!m) return { processed: false, detail: "queue empty" };
    const job = m.body;
    const auth = this.auths.get(job.authId);
    if (!auth) {
      return { processed: true, detail: `${m.id}: unknown authorization ${job.authId}, will retry then dead-letter` };
    }
    let detail: string;
    if (this.applied.has(job.dedupeId)) {
      detail = `${m.id}: already applied (${job.dedupeId}), acknowledged without a second ledger entry`;
    } else {
      this.apply(auth, job);
      this.applied.add(job.dedupeId);
      detail = `${m.id}: applied ${job.kind} for ${auth.id}`;
    }
    if (opts.crashAfterApply) return { processed: true, detail: detail + "; worker crashed before acknowledging, message returns after the visibility timeout" };
    this.queue.delete(m.id);
    return { processed: true, detail };
  }

  private apply(auth: Authorization, job: Job): void {
    if (job.kind === "place_order") {
      auth.status = "fulfilling";
      this.ledger.append(auth.id, "order_placed", `vendor:${job.vendor}`, { meals: job.meals ?? 0, vendor: job.vendor ?? "" }, this.iso());
      return;
    }
    const meals = job.meals ?? 0;
    auth.delivered += meals;
    this.ledger.append(auth.id, "delivered", `vendor:${auth.vendor}`, { meals, total: auth.delivered }, this.iso());
    if (auth.delivered >= auth.mealsApproved) {
      auth.status = "fulfilled";
      this.ledger.append(auth.id, "closed", "system", { delivered: auth.delivered, approved: auth.mealsApproved }, this.iso());
    }
  }

  advance(ms: number): void {
    (this.clock as { advance?: (n: number) => void }).advance?.(ms);
  }

  reconcile(): { authId: string; approved: number; delivered: number; ledgerDelivered: number; finding: string }[] {
    return [...this.auths.values()]
      .filter((a) => a.status !== "denied")
      .map((a) => {
        const ledgerDelivered = this.ledger.forAuth(a.id).filter((e) => e.type === "delivered").reduce((s, e) => s + Number(e.data.meals), 0);
        const finding =
          ledgerDelivered !== a.delivered ? "balance disagrees with ledger"
          : a.delivered > a.mealsApproved ? "over-delivered against authorization"
          : a.status === "fulfilled" ? "closed, audit-ready"
          : "open";
        return { authId: a.id, approved: a.mealsApproved, delivered: a.delivered, ledgerDelivered, finding };
      });
  }

  auditPacket(authId: string): { authorization: Authorization; events: LedgerEvent[]; chain: ReturnType<Ledger["verify"]>; phi: string } | undefined {
    const authorization = this.auths.get(authId);
    if (!authorization) return undefined;
    return {
      authorization,
      events: this.ledger.forAuth(authId),
      chain: this.ledger.verify(),
      phi: "Member name is never stored. Only a one-way token appears in the ledger and in this packet.",
    };
  }

  private iso(): string {
    return new Date(this.clock.now()).toISOString();
  }
}

export class FakeClock implements Clock {
  private t: number;

  constructor(t = Date.parse("2026-12-20T17:00:00Z")) {
    this.t = t;
  }
  now(): number {
    return this.t;
  }
  advance(ms: number): void {
    this.t += ms;
  }
}
