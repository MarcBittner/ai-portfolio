import { randomUUID } from "node:crypto";
import { and, desc, eq } from "drizzle-orm";
import { logAudit, recentAudit } from "./audit";
import type { Member } from "./auth";
import { PLANS, planOf, usage, workspaceRow } from "./billing";
import type { Db } from "./db";
import { AppError } from "./errors";
import { notifyQuotaReached } from "./notifications";
import { assertCan, can, canActOnPost, permissionsFor, roleMatrix } from "./permissions";
import { channels, members, postTargets, posts } from "./schema";
import { monthKey } from "./time";

export type PostInput = {
  title: string;
  brief: string;
  caption: string;
  channelIds: string[];
};

function clean(value: string, max: number, field: string): string {
  const text = value.trim();
  if (text.length > max) throw new AppError("BAD_INPUT", `${field} is longer than ${max} characters.`);
  return text;
}

async function postView(db: Db, post: typeof posts.$inferSelect) {
  const targets = await db.select().from(postTargets).where(eq(postTargets.postId, post.id));
  const [author] = await db.select().from(members).where(eq(members.id, post.authorId)).limit(1);
  return {
    id: post.id,
    workspaceId: post.workspaceId,
    title: post.title,
    brief: post.brief,
    caption: post.caption,
    status: post.status,
    scheduledFor: post.scheduledFor ? post.scheduledFor.toISOString() : null,
    createdAt: post.createdAt.toISOString(),
    monthKey: post.monthKey,
    author: author
      ? { id: author.id, name: author.name, role: author.role, email: author.email }
      : null,
    targets: targets.map((t) => ({
      id: t.id,
      channelId: t.channelId,
      platform: t.platform,
      status: t.status,
      attempts: t.attempts,
      lastError: t.lastError,
      publishedAt: t.publishedAt ? t.publishedAt.toISOString() : null,
    })),
  };
}

export async function stateView(db: Db, member: Member, now: Date) {
  const ws = await workspaceRow(db, member.workspaceId);
  const plan = planOf(ws.plan);
  const use = await usage(db, member.workspaceId, now);
  const channelRows = await db
    .select()
    .from(channels)
    .where(eq(channels.workspaceId, member.workspaceId));
  const postRows = await db
    .select()
    .from(posts)
    .where(eq(posts.workspaceId, member.workspaceId))
    .orderBy(desc(posts.createdAt), desc(posts.id));
  const memberRows = await db
    .select()
    .from(members)
    .where(eq(members.workspaceId, member.workspaceId));
  const views = [];
  for (const post of postRows) views.push(await postView(db, post));
  const activity = await recentAudit(db, member.workspaceId, 30);
  const memberNames = new Map(memberRows.map((m) => [m.id, m.name]));
  return {
    workspace: {
      id: ws.id,
      name: ws.name,
      plan: plan.id,
      planName: plan.name,
      planPriceCents: plan.priceCents,
      planStartedAt: ws.planStartedAt.toISOString(),
    },
    usage: use,
    channels: channelRows.map((c) => ({
      id: c.id,
      platform: c.platform,
      handle: c.handle,
      connected: c.connected,
    })),
    members: memberRows.map((m) => ({
      id: m.id,
      name: m.name,
      role: m.role,
      email: m.email,
    })),
    myPermissions: permissionsFor(member.role),
    posts: views,
    activity: activity.map((a) => ({
      id: String(a.id),
      memberId: a.memberId,
      memberName: a.memberId ? (memberNames.get(a.memberId) ?? "workspace") : "system",
      action: a.action,
      detail: a.detail,
      createdAt: a.createdAt.toISOString(),
    })),
  };
}

export async function createPost(db: Db, member: Member, input: PostInput, now: Date) {
  assertCan(member.role, "post:create");
  const title = clean(input.title, 120, "Title");
  if (!title) throw new AppError("BAD_INPUT", "A post needs a title.");
  const brief = clean(input.brief, 400, "Brief");
  const caption = clean(input.caption, 2200, "Caption");
  const ids = [...new Set(input.channelIds)];
  if (ids.length === 0) throw new AppError("BAD_INPUT", "Pick at least one connected channel.");
  const channelRows = [];
  for (const id of ids) {
    const [ch] = await db
      .select()
      .from(channels)
      .where(and(eq(channels.id, id), eq(channels.workspaceId, member.workspaceId)))
      .limit(1);
    if (!ch) throw new AppError("NOT_FOUND", `No channel "${id}" in this workspace.`);
    if (!ch.connected) {
      throw new AppError("BAD_INPUT", `${ch.platform} (${ch.handle}) is not connected in this workspace.`);
    }
    channelRows.push(ch);
  }
  const id = `p_${randomUUID().slice(0, 8)}`;
  const [post] = await db
    .insert(posts)
    .values({
      id,
      workspaceId: member.workspaceId,
      authorId: member.id,
      title,
      brief,
      caption,
      status: "draft",
      scheduledFor: null,
      createdAt: now,
      monthKey: monthKey(now),
    })
    .returning();
  await db.insert(postTargets).values(
    channelRows.map((ch) => ({
      id: `t_${randomUUID().slice(0, 8)}`,
      postId: id,
      channelId: ch.id,
      platform: ch.platform,
      status: "pending",
    })),
  );
  await logAudit(
    db,
    member.workspaceId,
    member.id,
    "post.created",
    `${member.name} created draft "${title}" for ${channelRows.map((c) => c.platform).join(", ")}.`,
    now,
  );
  return postView(db, post);
}

export async function schedulePost(
  db: Db,
  member: Member,
  postId: string,
  scheduledFor: Date,
  now: Date,
) {
  const [post] = await db
    .select()
    .from(posts)
    .where(and(eq(posts.id, postId), eq(posts.workspaceId, member.workspaceId)))
    .limit(1);
  if (!post) throw new AppError("NOT_FOUND", `No post "${postId}" in this workspace.`);
  assertCan(member.role, "post:schedule");
  if (!can(member.role, "post:schedule") || !canActOnPost(member, post, "post:schedule")) {
    throw new AppError(
      "FORBIDDEN",
      `Role "${member.role}" can only schedule posts they authored; "${post.title}" belongs to another member.`,
    );
  }
  if (post.status !== "draft" && post.status !== "scheduled") {
    throw new AppError("CONFLICT", `Post "${post.title}" is ${post.status} and cannot be scheduled again.`);
  }
  if (Number.isNaN(scheduledFor.getTime())) {
    throw new AppError("BAD_INPUT", "Scheduled time is not a valid date.");
  }
  if (post.status === "draft") {
    const use = await usage(db, member.workspaceId, now);
    if (use.postsUsed >= use.postsLimit) {
      const plan = planOf((await workspaceRow(db, member.workspaceId)).plan);
      const message = `${plan.name} plan allows ${use.postsLimit} scheduled posts this month (${use.postsUsed} used). Upgrade the plan to schedule "${post.title}".`;
      await logAudit(db, member.workspaceId, member.id, "quota.blocked", message, now);
      await notifyQuotaReached(db, member.workspaceId, member.id, use.month, message, now);
      throw new AppError("QUOTA_REACHED", message);
    }
  }
  const [updated] = await db
    .update(posts)
    .set({ status: "scheduled", scheduledFor })
    .where(eq(posts.id, post.id))
    .returning();
  await logAudit(
    db,
    member.workspaceId,
    member.id,
    "post.scheduled",
    `${member.name} scheduled "${post.title}" for ${scheduledFor.toISOString()}.`,
    now,
  );
  return postView(db, updated);
}

export function plansForUi() {
  return Object.values(PLANS);
}

export function matrixForUi() {
  return roleMatrix();
}
