import { randomUUID } from "node:crypto";
import { and, desc, eq, inArray } from "drizzle-orm";
import type { Db } from "./db";
import { AppError } from "./errors";
import { members, notificationPrefs, notifications } from "./schema";
import type { Member } from "./auth";

export const EVENTS = ["post_published", "post_failed", "quota_reached", "billing_receipt"] as const;
export type EventName = (typeof EVENTS)[number];

export function isEvent(value: string): value is EventName {
  return (EVENTS as readonly string[]).includes(value);
}

export type DispatchInput = {
  workspaceId: string;
  event: EventName;
  title: string;
  body: string;
  dedupeBase: string;
  recipientIds: string[];
  now: Date;
};

export async function dispatch(
  db: Db,
  input: DispatchInput,
): Promise<{ inserted: number; recipients: string[] }> {
  let inserted = 0;
  const recipients: string[] = [];
  for (const memberId of [...new Set(input.recipientIds)]) {
    const [pref] = await db
      .select()
      .from(notificationPrefs)
      .where(
        and(eq(notificationPrefs.memberId, memberId), eq(notificationPrefs.event, input.event)),
      )
      .limit(1);
    const inApp = pref ? pref.inApp : true;
    const email = pref ? pref.email : false;
    if (!inApp && !email) continue;
    recipients.push(memberId);
    const channels: ("in_app" | "email")[] = [];
    if (inApp) channels.push("in_app");
    if (email) channels.push("email");
    for (const channel of channels) {
      const dedupeKey = `${input.dedupeBase}:${input.event}:${memberId}:${channel}`;
      const rows = await db
        .insert(notifications)
        .values({
          id: `n_${randomUUID().slice(0, 10)}`,
          workspaceId: input.workspaceId,
          memberId,
          event: input.event,
          title: input.title,
          body: input.body,
          channel,
          read: false,
          dedupeKey,
          createdAt: input.now,
        })
        .onConflictDoNothing({ target: notifications.dedupeKey })
        .returning({ id: notifications.id });
      inserted += rows.length;
    }
  }
  return { inserted, recipients };
}

export async function memberIdsByRole(
  db: Db,
  workspaceId: string,
  roles: string[],
): Promise<string[]> {
  const rows = await db
    .select({ id: members.id })
    .from(members)
    .where(and(eq(members.workspaceId, workspaceId), inArray(members.role, roles)));
  return rows.map((r) => r.id);
}

export async function notifyPostEvent(
  db: Db,
  workspaceId: string,
  event: "post_published" | "post_failed",
  post: { id: string; title: string; authorId: string },
  detail: string,
  now: Date,
) {
  const staff = await memberIdsByRole(db, workspaceId, ["owner", "manager"]);
  const title = event === "post_published" ? `Published: ${post.title}` : `Publish failed: ${post.title}`;
  return dispatch(db, {
    workspaceId,
    event,
    title,
    body: detail,
    dedupeBase: `post:${post.id}:${event}`,
    recipientIds: [post.authorId, ...staff],
    now,
  });
}

export async function notifyQuotaReached(
  db: Db,
  workspaceId: string,
  actorId: string,
  month: string,
  message: string,
  now: Date,
) {
  const owners = await memberIdsByRole(db, workspaceId, ["owner"]);
  return dispatch(db, {
    workspaceId,
    event: "quota_reached",
    title: "Scheduled post quota reached",
    body: message,
    dedupeBase: `quota:${workspaceId}:${month}`,
    recipientIds: [...owners, actorId],
    now,
  });
}

export async function notificationsView(db: Db, member: Member) {
  const rows = await db
    .select()
    .from(notifications)
    .where(
      and(eq(notifications.workspaceId, member.workspaceId), eq(notifications.memberId, member.id)),
    )
    .orderBy(desc(notifications.createdAt), desc(notifications.id));
  const prefRows = await db
    .select()
    .from(notificationPrefs)
    .where(eq(notificationPrefs.memberId, member.id));
  const prefMap = new Map(prefRows.map((p) => [p.event, p]));
  return {
    inbox: rows
      .filter((r) => r.channel === "in_app")
      .map((r) => ({
        id: r.id,
        workspaceId: r.workspaceId,
        memberId: r.memberId,
        event: r.event,
        title: r.title,
        body: r.body,
        channel: r.channel,
        read: r.read,
        dedupeKey: r.dedupeKey,
        createdAt: r.createdAt.toISOString(),
      })),
    deliveryLog: rows
      .filter((r) => r.channel === "email")
      .map((r) => ({
        id: r.id,
        workspaceId: r.workspaceId,
        memberId: r.memberId,
        event: r.event,
        title: r.title,
        body: r.body,
        channel: r.channel,
        read: r.read,
        dedupeKey: r.dedupeKey,
        createdAt: r.createdAt.toISOString(),
        to: member.email,
        status: "sent (simulated)",
      })),
    unread: rows.filter((r) => r.channel === "in_app" && !r.read).length,
    events: [...EVENTS],
    prefs: EVENTS.map((event) => {
      const p = prefMap.get(event);
      return { event, inApp: p ? p.inApp : true, email: p ? p.email : false };
    }),
  };
}

export async function updateNotificationPref(
  db: Db,
  member: Member,
  event: string,
  inApp: boolean,
  email: boolean,
) {
  if (!isEvent(event)) throw new AppError("BAD_INPUT", `Unknown notification event "${event}".`);
  await db
    .insert(notificationPrefs)
    .values({ memberId: member.id, event, inApp, email })
    .onConflictDoUpdate({
      target: [notificationPrefs.memberId, notificationPrefs.event],
      set: { inApp, email },
    });
  return { event, inApp, email };
}

export async function markNotificationsRead(db: Db, member: Member): Promise<boolean> {
  await db
    .update(notifications)
    .set({ read: true })
    .where(
      and(
        eq(notifications.workspaceId, member.workspaceId),
        eq(notifications.memberId, member.id),
        eq(notifications.channel, "in_app"),
        eq(notifications.read, false),
      ),
    );
  return true;
}
