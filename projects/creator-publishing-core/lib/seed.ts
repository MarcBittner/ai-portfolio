import type { Db } from "./db";
import { EVENTS } from "./notifications";
import {
  auditLog,
  channels,
  members,
  notificationPrefs,
  notifications,
  postTargets,
  posts,
  workspaces,
} from "./schema";
import { addDays, addMinutes, monthKey } from "./time";

export const DEMO_WORKSPACE = "w_lumen";
export const OTHER_WORKSPACE = "w_north";

export async function seedDemo(db: Db, now: Date): Promise<void> {
  const month = monthKey(now);
  const planStart = addDays(now, -12);

  await db.insert(workspaces).values([
    { id: DEMO_WORKSPACE, name: "Lumen Studio", plan: "starter", planStartedAt: planStart },
    { id: OTHER_WORKSPACE, name: "Northwind Creators", plan: "pro", planStartedAt: addDays(now, -5) },
  ]);

  await db.insert(members).values([
    { id: "m_aisha", workspaceId: DEMO_WORKSPACE, name: "Aisha Rahman", email: "aisha@lumen.example", role: "owner" },
    { id: "m_ben", workspaceId: DEMO_WORKSPACE, name: "Ben Ortiz", email: "ben@lumen.example", role: "manager" },
    { id: "m_cleo", workspaceId: DEMO_WORKSPACE, name: "Cleo Park", email: "cleo@lumen.example", role: "creator" },
    { id: "m_dev", workspaceId: DEMO_WORKSPACE, name: "Dev Shah", email: "dev@lumen.example", role: "viewer" },
    { id: "m_nora", workspaceId: OTHER_WORKSPACE, name: "Nora Lind", email: "nora@northwind.example", role: "owner" },
  ]);

  await db.insert(channels).values([
    { id: "ch_ig", workspaceId: DEMO_WORKSPACE, platform: "instagram", handle: "@lumenstudio", connected: true },
    { id: "ch_x", workspaceId: DEMO_WORKSPACE, platform: "x", handle: "@lumenstudio", connected: true },
    { id: "ch_li", workspaceId: DEMO_WORKSPACE, platform: "linkedin", handle: "Lumen Studio", connected: false },
    { id: "ch_north", workspaceId: OTHER_WORKSPACE, platform: "instagram", handle: "@northwind", connected: true },
  ]);

  await db.insert(posts).values([
    {
      id: "p_due",
      workspaceId: DEMO_WORKSPACE,
      authorId: "m_cleo",
      title: "Behind the spring drop",
      brief: "Teaser for Friday's spring collection drop",
      caption: "The spring drop lands Friday. Soft pastels, easy layers, made for real days. #LumenStudio",
      status: "scheduled",
      scheduledFor: addMinutes(now, -5),
      createdAt: addDays(now, -2),
      monthKey: month,
    },
    {
      id: "p_tomorrow",
      workspaceId: DEMO_WORKSPACE,
      authorId: "m_ben",
      title: "Creator Q&A replay",
      brief: "Replay of the creator Q&A",
      caption: "Missed the live? The replay walks through our top three styling questions. #CreatorQandA",
      status: "scheduled",
      scheduledFor: addDays(now, 1),
      createdAt: addDays(now, -1),
      monthKey: month,
    },
    {
      id: "p_sat",
      workspaceId: DEMO_WORKSPACE,
      authorId: "m_cleo",
      title: "Styling three ways",
      brief: "One set styled three ways",
      caption: "One set, three ways: weekday errands, studio day, weekend dinner. #LumenLove",
      status: "scheduled",
      scheduledFor: addDays(now, 2),
      createdAt: addDays(now, -1),
      monthKey: month,
    },
    {
      id: "p_mon",
      workspaceId: DEMO_WORKSPACE,
      authorId: "m_aisha",
      title: "Workspace tips for new brands",
      brief: "Five settings to check before a first campaign",
      caption: "New brand account? Five workspace settings to set before your first campaign. #LumenTips",
      status: "scheduled",
      scheduledFor: addDays(now, 3),
      createdAt: now,
      monthKey: month,
    },
    {
      id: "p_draft",
      workspaceId: DEMO_WORKSPACE,
      authorId: "m_cleo",
      title: "Spring launch",
      brief: "Spring launch: new pastel set, 20% off this week",
      caption: "",
      status: "draft",
      scheduledFor: null,
      createdAt: now,
      monthKey: month,
    },
  ]);

  await db.insert(postTargets).values([
    { id: "t_due_ig", postId: "p_due", channelId: "ch_ig", platform: "instagram", status: "pending" },
    { id: "t_due_x", postId: "p_due", channelId: "ch_x", platform: "x", status: "pending" },
    { id: "t_tom_ig", postId: "p_tomorrow", channelId: "ch_ig", platform: "instagram", status: "pending" },
    { id: "t_sat_x", postId: "p_sat", channelId: "ch_x", platform: "x", status: "pending" },
    { id: "t_mon_ig", postId: "p_mon", channelId: "ch_ig", platform: "instagram", status: "pending" },
    { id: "t_draft_ig", postId: "p_draft", channelId: "ch_ig", platform: "instagram", status: "pending" },
    { id: "t_draft_x", postId: "p_draft", channelId: "ch_x", platform: "x", status: "pending" },
  ]);

  const prefs = await db.select().from(members);
  const prefRows = prefs.flatMap((m) =>
    EVENTS.map((event) => ({
      memberId: m.id,
      event,
      inApp: true,
      email: event === "billing_receipt" && m.role === "owner",
    })),
  );
  await db.insert(notificationPrefs).values(prefRows);

  await db.insert(notifications).values([
    {
      id: "n_seed_aisha",
      workspaceId: DEMO_WORKSPACE,
      memberId: "m_aisha",
      event: "billing_receipt",
      title: "Starter plan active",
      body: "5 scheduled posts and 2 connected channels included each month.",
      channel: "in_app",
      read: false,
      dedupeKey: "seed:starter:w_lumen:m_aisha:in_app",
      createdAt: addDays(now, -12),
    },
  ]);

  await db.insert(auditLog).values([
    {
      workspaceId: DEMO_WORKSPACE,
      memberId: "m_cleo",
      action: "post.created",
      detail: "Cleo Park opened the Spring launch draft for Instagram and X.",
      createdAt: addMinutes(now, -50),
    },
    {
      workspaceId: DEMO_WORKSPACE,
      memberId: "m_aisha",
      action: "plan.reviewed",
      detail: "Starter plan: 4 of 5 scheduled posts used this month; LinkedIn not connected.",
      createdAt: addMinutes(now, -20),
    },
  ]);
}
