import { and, desc, eq, inArray } from "drizzle-orm";
import { logAudit } from "./audit";
import type { Member } from "./auth";
import type { Db } from "./db";
import { AppError } from "./errors";
import { dispatch, memberIdsByRole } from "./notifications";
import { assertCan } from "./permissions";
import { billingEvents, channels, invoices, members, posts, workspaces } from "./schema";
import { DAY_MS, formatUsd, monthKey } from "./time";

export type PlanId = "starter" | "pro" | "agency";

export type Plan = {
  id: PlanId;
  name: string;
  priceCents: number;
  channels: number;
  postsPerMonth: number;
  seats: number;
  approvals: boolean;
};

export const PLAN_ORDER: PlanId[] = ["starter", "pro", "agency"];

export const PLANS: Record<PlanId, Plan> = {
  starter: {
    id: "starter",
    name: "Starter",
    priceCents: 1900,
    channels: 2,
    postsPerMonth: 5,
    seats: 5,
    approvals: false,
  },
  pro: {
    id: "pro",
    name: "Pro",
    priceCents: 4900,
    channels: 5,
    postsPerMonth: 30,
    seats: 10,
    approvals: true,
  },
  agency: {
    id: "agency",
    name: "Agency",
    priceCents: 19900,
    channels: 15,
    postsPerMonth: 200,
    seats: 30,
    approvals: true,
  },
};

export const PERIOD_DAYS = 30;

export function isPlan(value: string): value is PlanId {
  return (PLAN_ORDER as string[]).includes(value);
}

export function planOf(id: string): Plan {
  return isPlan(id) ? PLANS[id] : PLANS.starter;
}

export async function workspaceRow(db: Db, workspaceId: string) {
  const [ws] = await db.select().from(workspaces).where(eq(workspaces.id, workspaceId)).limit(1);
  if (!ws) throw new AppError("NOT_FOUND", `Workspace ${workspaceId} not found.`);
  return ws;
}

export async function usage(db: Db, workspaceId: string, now: Date) {
  const ws = await workspaceRow(db, workspaceId);
  const plan = planOf(ws.plan);
  const month = monthKey(now);
  const scheduled = await db
    .select({ id: posts.id })
    .from(posts)
    .where(
      and(
        eq(posts.workspaceId, workspaceId),
        eq(posts.monthKey, month),
        inArray(posts.status, ["scheduled", "publishing", "published"]),
      ),
    );
  const connected = await db
    .select({ id: channels.id })
    .from(channels)
    .where(and(eq(channels.workspaceId, workspaceId), eq(channels.connected, true)));
  const seats = await db
    .select({ id: members.id })
    .from(members)
    .where(eq(members.workspaceId, workspaceId));
  return {
    month,
    postsUsed: scheduled.length,
    postsLimit: plan.postsPerMonth,
    channelsUsed: connected.length,
    channelsLimit: plan.channels,
    seatsUsed: seats.length,
    seatsLimit: plan.seats,
  };
}

export type Proration = {
  fromPlan: PlanId;
  toPlan: PlanId;
  daysElapsed: number;
  daysRemaining: number;
  periodDays: number;
  amountCents: number;
  explanation: string;
};

export function previewProration(
  from: PlanId,
  to: PlanId,
  planStartedAt: Date,
  now: Date,
): Proration {
  if (from === to) throw new AppError("BAD_INPUT", `Workspace is already on the ${PLANS[from].name} plan.`);
  if (PLANS[to].priceCents <= PLANS[from].priceCents) {
    throw new AppError(
      "BAD_INPUT",
      `Only upgrades are available in this demo; ${PLANS[to].name} is not above ${PLANS[from].name}.`,
    );
  }
  const elapsedMs = Math.max(0, now.getTime() - planStartedAt.getTime());
  const daysElapsed = Math.min(PERIOD_DAYS, Math.floor(elapsedMs / DAY_MS));
  const daysRemaining = PERIOD_DAYS - daysElapsed;
  const diff = PLANS[to].priceCents - PLANS[from].priceCents;
  const amountCents = Math.round((diff * daysRemaining) / PERIOD_DAYS);
  const explanation = `${PLANS[to].name} costs ${formatUsd(PLANS[to].priceCents)}/mo vs ${PLANS[from].name} ${formatUsd(PLANS[from].priceCents)}/mo: ${formatUsd(diff)} difference, ${daysRemaining} of ${PERIOD_DAYS} days left in the period, so ${formatUsd(amountCents)} is due now.`;
  return {
    fromPlan: from,
    toPlan: to,
    daysElapsed,
    daysRemaining,
    periodDays: PERIOD_DAYS,
    amountCents,
    explanation,
  };
}

export type InvoiceView = {
  id: string;
  workspaceId: string;
  fromPlan: string;
  toPlan: string;
  amountCents: number;
  status: string;
  createdAt: string;
  paidAt: string | null;
  webhookEventId: string;
};

export function invoiceView(row: typeof invoices.$inferSelect): InvoiceView {
  return {
    id: row.id,
    workspaceId: row.workspaceId,
    fromPlan: row.fromPlan,
    toPlan: row.toPlan,
    amountCents: row.amountCents,
    status: row.status,
    createdAt: row.createdAt.toISOString(),
    paidAt: row.paidAt ? row.paidAt.toISOString() : null,
    webhookEventId: `evt_invoice_paid_${row.id}`,
  };
}

export async function billingView(db: Db, member: Member, now: Date) {
  assertCan(member.role, "billing:view");
  const ws = await workspaceRow(db, member.workspaceId);
  const plan = planOf(ws.plan);
  const use = await usage(db, member.workspaceId, now);
  const invoiceRows = await db
    .select()
    .from(invoices)
    .where(eq(invoices.workspaceId, member.workspaceId))
    .orderBy(desc(invoices.createdAt), desc(invoices.id));
  const eventRows = await db
    .select()
    .from(billingEvents)
    .where(eq(billingEvents.workspaceId, member.workspaceId))
    .orderBy(desc(billingEvents.receivedAt), desc(billingEvents.id));
  const currentIndex = PLAN_ORDER.indexOf(plan.id);
  const upgrades = PLAN_ORDER.slice(currentIndex + 1).map((to) =>
    previewProration(plan.id, to, ws.planStartedAt, now),
  );
  return {
    workspaceId: ws.id,
    plan,
    planStartedAt: ws.planStartedAt.toISOString(),
    usage: use,
    plans: PLAN_ORDER.map((id) => PLANS[id]),
    upgrades,
    invoices: invoiceRows.map(invoiceView),
    events: eventRows.map((e) => ({
      id: e.id,
      type: e.type,
      workspaceId: e.workspaceId,
      payload: e.payload,
      receivedAt: e.receivedAt.toISOString(),
    })),
  };
}

export async function changePlan(db: Db, member: Member, toPlan: string, now: Date) {
  assertCan(member.role, "billing:manage");
  if (!isPlan(toPlan)) throw new AppError("BAD_INPUT", `Unknown plan "${toPlan}".`);
  const ws = await workspaceRow(db, member.workspaceId);
  const from = planOf(ws.plan);
  const proration = previewProration(from.id, toPlan, ws.planStartedAt, now);
  const id = `inv_${now.getTime().toString(36)}_${toPlan}`;
  const [invoice] = await db
    .insert(invoices)
    .values({
      id,
      workspaceId: member.workspaceId,
      fromPlan: from.id,
      toPlan,
      amountCents: proration.amountCents,
      status: "due",
      createdAt: now,
    })
    .returning();
  await logAudit(
    db,
    member.workspaceId,
    member.id,
    "billing.invoice_opened",
    `${member.name} opened invoice ${id}: ${from.name} -> ${PLANS[toPlan].name}, ${formatUsd(proration.amountCents)} due now.`,
    now,
  );
  return invoiceView(invoice);
}

export async function deliverInvoicePaid(
  db: Db,
  member: Member,
  invoiceId: string,
  eventIdInput: string | null,
  now: Date,
) {
  assertCan(member.role, "billing:manage");
  const [invoice] = await db
    .select()
    .from(invoices)
    .where(and(eq(invoices.id, invoiceId), eq(invoices.workspaceId, member.workspaceId)))
    .limit(1);
  if (!invoice) throw new AppError("NOT_FOUND", `No invoice "${invoiceId}" in this workspace.`);
  const eventId = eventIdInput?.trim() || `evt_invoice_paid_${invoice.id}`;
  const [seen] = await db
    .select()
    .from(billingEvents)
    .where(eq(billingEvents.id, eventId))
    .limit(1);
  const ws = await workspaceRow(db, member.workspaceId);
  if (seen) {
    return {
      applied: false,
      duplicate: true,
      eventId,
      plan: ws.plan,
      notifications: 0,
      message: `Event ${eventId} was already processed; this delivery changed nothing.`,
    };
  }
  if (invoice.status === "paid") {
    return {
      applied: false,
      duplicate: true,
      eventId,
      plan: ws.plan,
      notifications: 0,
      message: `Invoice ${invoice.id} was already paid by an earlier event; this delivery changed nothing.`,
    };
  }
  await db.insert(billingEvents).values({
    id: eventId,
    type: "invoice.paid",
    workspaceId: member.workspaceId,
    payload: JSON.stringify({
      invoiceId: invoice.id,
      amountCents: invoice.amountCents,
      toPlan: invoice.toPlan,
    }),
    receivedAt: now,
  });
  await db
    .update(invoices)
    .set({ status: "paid", paidAt: now })
    .where(eq(invoices.id, invoice.id));
  await db
    .update(workspaces)
    .set({ plan: invoice.toPlan, planStartedAt: now })
    .where(eq(workspaces.id, member.workspaceId));
  const newPlan = planOf(invoice.toPlan);
  await logAudit(
    db,
    member.workspaceId,
    member.id,
    "billing.plan_changed",
    `${eventId} processed: invoice ${invoice.id} paid (${formatUsd(invoice.amountCents)}), plan is now ${newPlan.name}.`,
    now,
  );
  const owners = await memberIdsByRole(db, member.workspaceId, ["owner"]);
  const sent = await dispatch(db, {
    workspaceId: member.workspaceId,
    event: "billing_receipt",
    title: `Receipt: ${newPlan.name} plan`,
    body: `${formatUsd(invoice.amountCents)} paid on invoice ${invoice.id}. Plan moved to ${newPlan.name}: ${newPlan.postsPerMonth} scheduled posts and ${newPlan.channels} connected channels a month.`,
    dedupeBase: `invoice:${invoice.id}`,
    recipientIds: owners,
    now,
  });
  return {
    applied: true,
    duplicate: false,
    eventId,
    plan: invoice.toPlan,
    notifications: sent.inserted,
    message: `Applied ${eventId}: invoice ${invoice.id} paid and the plan is now ${newPlan.name}.`,
  };
}

export async function connectChannel(db: Db, member: Member, channelId: string, now: Date) {
  assertCan(member.role, "channel:connect");
  const [channel] = await db
    .select()
    .from(channels)
    .where(and(eq(channels.id, channelId), eq(channels.workspaceId, member.workspaceId)))
    .limit(1);
  if (!channel) throw new AppError("NOT_FOUND", `No channel "${channelId}" in this workspace.`);
  if (channel.connected) {
    throw new AppError("BAD_INPUT", `${channel.platform} (${channel.handle}) is already connected.`);
  }
  const use = await usage(db, member.workspaceId, now);
  if (use.channelsUsed >= use.channelsLimit) {
    throw new AppError(
      "QUOTA_REACHED",
      `Current plan allows ${use.channelsLimit} connected channels (${use.channelsUsed} used). Upgrade the plan to connect ${channel.platform}.`,
    );
  }
  const [updated] = await db
    .update(channels)
    .set({ connected: true })
    .where(eq(channels.id, channel.id))
    .returning();
  await logAudit(
    db,
    member.workspaceId,
    member.id,
    "channel.connected",
    `${member.name} connected ${channel.platform} (${channel.handle}).`,
    now,
  );
  return updated;
}

