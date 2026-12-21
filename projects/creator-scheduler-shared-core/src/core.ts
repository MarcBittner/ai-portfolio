import { createHmac, timingSafeEqual } from "node:crypto";
import { and, asc, count, desc, eq, inArray, lte, or, sql } from "drizzle-orm";
import { audit, billingEvents, channelPublished, clock, members, mutes, notifications, posts, workspaces, type Db, type Store } from "./db.ts";

export const TOKEN_SECRET = "demo-token-secret";
export const BILLING_SECRET = "demo-billing-secret";

export type Role = "viewer" | "editor" | "owner";
const RANK: Record<Role, number> = { viewer: 1, editor: 2, owner: 3 };

export const ACTIONS = {
  "post.view": "viewer",
  "post.schedule": "editor",
  "post.cancel": "editor",
  "billing.view": "owner",
  "member.invite": "owner",
} as const satisfies Record<string, Role>;
export type Action = keyof typeof ACTIONS;

export const PLANS = {
  free: { maxScheduled: 3, channels: ["instagram"] },
  pro: { maxScheduled: 50, channels: ["instagram", "pinterest", "tiktok"] },
} as const;
type PlanId = keyof typeof PLANS;

export type Decision = { ok: true } | { ok: false; code: string; reason: string };
export type Who = { userId: string | null; client: string; quiet?: boolean };

export class Denied extends Error {
  code: string;
  constructor(code: string, reason: string) {
    super(reason);
    this.code = code;
  }
}

const b64 = (s: string) => Buffer.from(s).toString("base64url");
const mac = (secret: string, data: string) => createHmac("sha256", secret).update(data).digest("hex");

export function signToken(userId: string, ttlSeconds = 3600, nowMs = Date.now()): string {
  const payload = b64(JSON.stringify({ sub: userId, exp: Math.floor(nowMs / 1000) + ttlSeconds }));
  return `${payload}.${mac(TOKEN_SECRET, payload)}`;
}

export function verifyToken(token: string | undefined, nowMs = Date.now()): string | null {
  if (!token) return null;
  const [payload, sig] = token.split(".");
  if (!payload || !sig) return null;
  const want = Buffer.from(mac(TOKEN_SECRET, payload));
  const got = Buffer.from(sig);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return null;
  try {
    const { sub, exp } = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    return typeof sub === "string" && exp > nowMs / 1000 ? sub : null;
  } catch {
    return null;
  }
}

export async function now(db: Db): Promise<number> {
  return (await db.select().from(clock).where(eq(clock.id, 1)))[0]?.now ?? 0;
}

async function record(db: Db, who: Who, action: string, d: Decision, detail: string): Promise<Decision> {
  if (who.quiet) return d;
  await db.insert(audit).values({
    at: await now(db),
    actor: who.userId ?? "anonymous",
    client: who.client,
    action,
    decision: d.ok ? "allow" : d.code,
    detail: d.ok ? detail : d.reason,
  });
  return d;
}

export async function planOf(db: Db, workspaceId: string): Promise<PlanId> {
  const w = (await db.select().from(workspaces).where(eq(workspaces.id, workspaceId)))[0];
  return (w?.plan as PlanId) ?? "free";
}

export async function authorize(db: Db, who: Who, workspaceId: string, action: Action, opts: { channel?: string } = {}): Promise<Decision> {
  const deny = (code: string, reason: string) => record(db, who, action, { ok: false, code, reason }, workspaceId);
  if (!who.userId) return deny("UNAUTHENTICATED", "no valid session token");
  const m = (await db.select().from(members).where(and(eq(members.workspaceId, workspaceId), eq(members.userId, who.userId))))[0];
  if (!m) return deny("NOT_MEMBER", `${who.userId} is not a member of workspace ${workspaceId}`);
  const need = ACTIONS[action];
  if (RANK[m.role as Role] < RANK[need]) return deny("ROLE_TOO_LOW", `${action} needs ${need}; ${who.userId} is ${m.role}`);
  const plan = PLANS[await planOf(db, workspaceId)];
  if (opts.channel !== undefined && !(plan.channels as readonly string[]).includes(opts.channel))
    return deny("CHANNEL_NOT_ON_PLAN", `${opts.channel} is not included in the ${await planOf(db, workspaceId)} plan`);
  if (action === "post.schedule") {
    const [{ n }] = await db
      .select({ n: count() })
      .from(posts)
      .where(and(eq(posts.workspaceId, workspaceId), inArray(posts.status, ["scheduled", "publishing"])));
    if (n >= plan.maxScheduled) return deny("PLAN_LIMIT", `the ${await planOf(db, workspaceId)} plan allows ${plan.maxScheduled} scheduled posts`);
  }
  return record(db, who, action, { ok: true }, `${workspaceId} as ${m.role}`);
}

export async function require_(db: Db, who: Who, workspaceId: string, action: Action, opts: { channel?: string } = {}): Promise<void> {
  const d = await authorize(db, who, workspaceId, action, opts);
  if (!d.ok) throw new Denied(d.code, d.reason);
}

export async function schedulePost(db: Db, who: Who, i: { workspaceId: string; channel: string; body: string; inMinutes: number }) {
  await require_(db, who, i.workspaceId, "post.schedule", { channel: i.channel });
  const t = await now(db);
  const at = t + Math.max(0, Math.floor(i.inMinutes));
  const [row] = await db
    .insert(posts)
    .values({ workspaceId: i.workspaceId, authorId: who.userId!, channel: i.channel, body: i.body.slice(0, 280), runAt: at, nextAt: at })
    .returning();
  return row;
}

export async function cancelPost(db: Db, who: Who, id: number) {
  const p = (await db.select().from(posts).where(eq(posts.id, id)))[0];
  if (!p) throw new Denied("NOT_FOUND", `no post ${id}`);
  await require_(db, who, p.workspaceId, "post.cancel");
  if (p.status !== "scheduled") throw new Denied("NOT_CANCELLABLE", `post ${id} is ${p.status}`);
  return (await db.update(posts).set({ status: "cancelled" }).where(eq(posts.id, id)).returning())[0];
}

export async function listPosts(db: Db, who: Who, workspaceId: string) {
  await require_(db, who, workspaceId, "post.view");
  return db.select().from(posts).where(eq(posts.workspaceId, workspaceId)).orderBy(asc(posts.id));
}

export async function notify(db: Db, userIds: string[], kind: string, dedupeKey: string, body: string): Promise<number> {
  const at = await now(db);
  let sent = 0;
  for (const userId of userIds) {
    const muted = await db.select().from(mutes).where(and(eq(mutes.userId, userId), eq(mutes.kind, kind)));
    for (const via of ["in-app", "email"]) {
      if (muted.some((m) => m.via === via)) continue;
      const r = await db.insert(notifications).values({ userId, kind, dedupeKey, via, body, at }).onConflictDoNothing().returning();
      sent += r.length;
    }
  }
  return sent;
}

async function ownersOf(db: Db, workspaceId: string): Promise<string[]> {
  return (await db.select().from(members).where(and(eq(members.workspaceId, workspaceId), eq(members.role, "owner")))).map((m) => m.userId);
}

export function signBilling(body: string): string {
  return mac(BILLING_SECRET, body);
}

export type BillingResult = { status: number; result: string };

export async function receiveBilling(store: Store, raw: string, signature: string): Promise<BillingResult> {
  const want = Buffer.from(signBilling(raw));
  const got = Buffer.from(signature);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return { status: 400, result: "bad signature" };
  let ev: any;
  try {
    ev = JSON.parse(raw);
  } catch {
    return { status: 400, result: "bad json" };
  }
  if (typeof ev?.id !== "string" || typeof ev?.type !== "string" || typeof ev?.created !== "number" || typeof ev?.data?.workspace !== "string")
    return { status: 400, result: "bad event" };
  const { db } = store;
  return db.transaction(async (tx) => {
    const fresh = await tx.insert(billingEvents).values({ eventId: ev.id, type: ev.type }).onConflictDoNothing().returning();
    if (!fresh.length) return { status: 200, result: "duplicate event ignored" };
    const ws = ev.data.workspace;
    const w = (await tx.select().from(workspaces).where(eq(workspaces.id, ws)))[0];
    if (!w) return { status: 200, result: "unknown workspace ignored" };
    const owners = await ownersOf(tx as unknown as Db, ws);
    if (ev.type === "customer.subscription.updated") {
      if (!(ev.data.plan in PLANS)) return { status: 200, result: "unknown plan ignored" };
      if (ev.created <= w.planEventAt) return { status: 200, result: "stale event ignored" };
      await tx.update(workspaces).set({ plan: ev.data.plan, planEventAt: ev.created }).where(eq(workspaces.id, ws));
      await notify(tx as unknown as Db, owners, "billing.plan", `plan:${ev.id}`, `${w.name} is now on the ${ev.data.plan} plan`);
      return { status: 200, result: `plan set to ${ev.data.plan}` };
    }
    if (ev.type === "invoice.payment_failed") {
      const n = await notify(tx as unknown as Db, owners, "billing.payment_failed", `invoice:${ev.data.invoice}`, `Payment failed for invoice ${ev.data.invoice}`);
      return { status: 200, result: n ? "owners notified" : "owners already notified for this invoice" };
    }
    return { status: 200, result: "event type not handled" };
  });
}

export const MAX_ATTEMPTS = 4;
const LEASE = 5;

type Sent = { externalId: string };

async function sendToChannel(db: Db, p: typeof posts.$inferSelect, attempt: number): Promise<Sent> {
  const key = `post-${p.id}`;
  const done = (await db.select().from(channelPublished).where(eq(channelPublished.idempotencyKey, key)))[0];
  if (done) return { externalId: done.externalId };
  if (p.body.includes("[reject]")) throw new Denied("PERMANENT", `${p.channel} rejected the post: media type not allowed`);
  if (p.body.includes("[down]")) throw new Denied("RETRY", `${p.channel} returned 503`);
  if (p.body.includes("[rate-limit]") && attempt <= 2) throw new Denied("RETRY", `${p.channel} returned 429`);
  const externalId = `${p.channel}-${1000 + p.id}`;
  await db.insert(channelPublished).values({ idempotencyKey: key, channel: p.channel, body: p.body, externalId });
  if (p.body.includes("[lose-reply]") && attempt === 1) throw new Denied("RETRY", `${p.channel} timed out after accepting the post`);
  return { externalId };
}

export type TickResult = { now: number; published: number; retried: number; failed: number; crashed: number };

export async function tick(store: Store, minutes: number): Promise<TickResult> {
  const { db } = store;
  const t = (await now(db)) + Math.max(0, Math.floor(minutes));
  await db.update(clock).set({ now: t }).where(eq(clock.id, 1));
  const out: TickResult = { now: t, published: 0, retried: 0, failed: 0, crashed: 0 };
  for (let guard = 0; guard < 200; guard++) {
    const p = await db.transaction(async (tx) => {
      const due = await tx
        .select({ id: posts.id })
        .from(posts)
        .where(or(and(eq(posts.status, "scheduled"), lte(posts.nextAt, t)), and(eq(posts.status, "publishing"), lte(posts.leaseUntil, t))))
        .orderBy(asc(posts.id))
        .limit(1);
      const id = due[0]?.id;
      if (id === undefined) return null;
      return (await tx.update(posts).set({ status: "publishing", attempts: sql`${posts.attempts} + 1`, leaseUntil: t + LEASE }).where(eq(posts.id, id)).returning())[0];
    });
    if (!p) break;
    if (p.body.includes("[crash]") && p.attempts === 1) {
      out.crashed++;
      continue;
    }
    try {
      const sent = await sendToChannel(db, p, p.attempts);
      await db.update(posts).set({ status: "published", externalId: sent.externalId, leaseUntil: null, lastError: null }).where(eq(posts.id, p.id));
      await notify(db, [p.authorId], "post.published", `published:${p.id}`, `Your ${p.channel} post went out`);
      out.published++;
    } catch (e) {
      const retry = e instanceof Denied && e.code === "RETRY" && p.attempts < MAX_ATTEMPTS;
      const msg = e instanceof Error ? e.message : String(e);
      if (retry) {
        await db.update(posts).set({ status: "scheduled", nextAt: t + 2 ** p.attempts, leaseUntil: null, lastError: msg }).where(eq(posts.id, p.id));
        out.retried++;
      } else {
        await db.update(posts).set({ status: "failed", leaseUntil: null, lastError: msg }).where(eq(posts.id, p.id));
        const who = [...new Set([p.authorId, ...(await ownersOf(db, p.workspaceId))])];
        await notify(db, who, "post.failed", `failed:${p.id}`, `Your ${p.channel} post failed: ${msg}`);
        out.failed++;
      }
    }
  }
  return out;
}

export async function snapshot(db: Db, workspaceId: string) {
  const w = (await db.select().from(workspaces).where(eq(workspaces.id, workspaceId)))[0];
  const published = await db.select().from(channelPublished);
  return { workspace: w, channelPublishCount: published.length, now: await now(db) };
}

export async function recentAudit(db: Db, limit = 12) {
  return db.select().from(audit).orderBy(desc(audit.seq)).limit(limit);
}
