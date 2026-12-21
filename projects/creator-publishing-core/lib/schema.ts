import {
  integer,
  primaryKey,
  sqliteTable,
  text,
  uniqueIndex,
} from "drizzle-orm/sqlite-core";

const ts = { mode: "timestamp_ms" as const };

export const workspaces = sqliteTable("workspaces", {
  id: text("id").primaryKey(),
  name: text("name").notNull(),
  plan: text("plan").notNull().default("starter"),
  planStartedAt: integer("plan_started_at", ts).notNull(),
});

export const members = sqliteTable("members", {
  id: text("id").primaryKey(),
  workspaceId: text("workspace_id").notNull(),
  name: text("name").notNull(),
  email: text("email").notNull(),
  role: text("role").notNull(),
});

export const sessions = sqliteTable("sessions", {
  token: text("token").primaryKey(),
  memberId: text("member_id").notNull(),
  createdAt: integer("created_at", ts).notNull(),
  expiresAt: integer("expires_at", ts).notNull(),
});

export const channels = sqliteTable("channels", {
  id: text("id").primaryKey(),
  workspaceId: text("workspace_id").notNull(),
  platform: text("platform").notNull(),
  handle: text("handle").notNull(),
  connected: integer("connected", { mode: "boolean" }).notNull().default(true),
});

export const posts = sqliteTable("posts", {
  id: text("id").primaryKey(),
  workspaceId: text("workspace_id").notNull(),
  authorId: text("author_id").notNull(),
  title: text("title").notNull(),
  brief: text("brief").notNull().default(""),
  caption: text("caption").notNull().default(""),
  status: text("status").notNull().default("draft"),
  scheduledFor: integer("scheduled_for", ts),
  createdAt: integer("created_at", ts).notNull(),
  monthKey: text("month_key").notNull(),
});

export const postTargets = sqliteTable("post_targets", {
  id: text("id").primaryKey(),
  postId: text("post_id").notNull(),
  channelId: text("channel_id").notNull(),
  platform: text("platform").notNull(),
  status: text("status").notNull().default("pending"),
  attempts: integer("attempts").notNull().default(0),
  lastError: text("last_error"),
  publishedAt: integer("published_at", ts),
});

export const invoices = sqliteTable("invoices", {
  id: text("id").primaryKey(),
  workspaceId: text("workspace_id").notNull(),
  fromPlan: text("from_plan").notNull(),
  toPlan: text("to_plan").notNull(),
  amountCents: integer("amount_cents").notNull(),
  status: text("status").notNull().default("due"),
  createdAt: integer("created_at", ts).notNull(),
  paidAt: integer("paid_at", ts),
});

export const billingEvents = sqliteTable("billing_events", {
  id: text("id").primaryKey(),
  type: text("type").notNull(),
  workspaceId: text("workspace_id").notNull(),
  payload: text("payload").notNull(),
  receivedAt: integer("received_at", ts).notNull(),
});

export const notifications = sqliteTable(
  "notifications",
  {
    id: text("id").primaryKey(),
    workspaceId: text("workspace_id").notNull(),
    memberId: text("member_id").notNull(),
    event: text("event").notNull(),
    title: text("title").notNull(),
    body: text("body").notNull(),
    channel: text("channel").notNull(),
    read: integer("read", { mode: "boolean" }).notNull().default(false),
    dedupeKey: text("dedupe_key").notNull(),
    createdAt: integer("created_at", ts).notNull(),
  },
  (t) => [uniqueIndex("notifications_dedupe").on(t.dedupeKey)],
);

export const notificationPrefs = sqliteTable(
  "notification_prefs",
  {
    memberId: text("member_id").notNull(),
    event: text("event").notNull(),
    inApp: integer("in_app", { mode: "boolean" }).notNull().default(true),
    email: integer("email", { mode: "boolean" }).notNull().default(false),
  },
  (t) => [primaryKey({ columns: [t.memberId, t.event] })],
);

export const jobRuns = sqliteTable(
  "job_runs",
  {
    id: integer("id").primaryKey({ autoIncrement: true }),
    workspaceId: text("workspace_id").notNull(),
    postId: text("post_id").notNull(),
    targetId: text("target_id").notNull(),
    attempt: integer("attempt").notNull(),
    status: text("status").notNull(),
    error: text("error"),
    startedAt: integer("started_at", ts).notNull(),
  },
  (t) => [uniqueIndex("job_runs_target_attempt").on(t.targetId, t.attempt)],
);

export const auditLog = sqliteTable("audit_log", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  workspaceId: text("workspace_id").notNull(),
  memberId: text("member_id"),
  action: text("action").notNull(),
  detail: text("detail").notNull(),
  createdAt: integer("created_at", ts).notNull(),
});
