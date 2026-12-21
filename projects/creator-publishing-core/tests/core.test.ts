import { and, eq } from "drizzle-orm";
import { sql } from "drizzle-orm";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { Member } from "../lib/auth";
import {
  billingView,
  changePlan,
  connectChannel,
  deliverInvoicePaid,
  previewProration,
  usage,
} from "../lib/billing";
import { createStore, type Store } from "../lib/db";
import { AppError } from "../lib/errors";
import { notificationsView, updateNotificationPref } from "../lib/notifications";
import { createPost, schedulePost, stateView } from "../lib/posts";
import { jobRuns, members, notifications } from "../lib/schema";
import { runDue, simulatedFailure } from "../lib/scheduler";
import { addDays, monthKey } from "../lib/time";

const NOW = new Date("2026-12-20T18:00:00Z");

async function member(store: Store, id: string): Promise<Member> {
  const [row] = await store.db.select().from(members).where(eq(members.id, id)).limit(1);
  if (!row) throw new Error(`missing member ${id}`);
  return row;
}

async function expectCode(fn: () => Promise<unknown>, code: string): Promise<AppError> {
  try {
    await fn();
  } catch (error) {
    expect(error).toBeInstanceOf(AppError);
    expect((error as AppError).code).toBe(code);
    return error as AppError;
  }
  throw new Error(`expected AppError ${code}`);
}

describe("shared core", () => {
  let store: Store;
  let aisha: Member;
  let ben: Member;
  let cleo: Member;
  let dev: Member;
  let nora: Member;

  beforeAll(async () => {
    store = await createStore({ now: NOW });
    aisha = await member(store, "m_aisha");
    ben = await member(store, "m_ben");
    cleo = await member(store, "m_cleo");
    dev = await member(store, "m_dev");
    nora = await member(store, "m_nora");
  });

  afterAll(async () => {
    await store.client.close();
  });

  it("seeds a starter workspace at 4 of 5 scheduled posts and 2 of 2 channels", async () => {
    const use = await usage(store.db, "w_lumen", NOW);
    expect(use.postsUsed).toBe(4);
    expect(use.postsLimit).toBe(5);
    expect(use.channelsUsed).toBe(2);
    expect(use.channelsLimit).toBe(2);
    const state = await stateView(store.db, cleo, NOW);
    expect(state.workspace.name).toBe("Lumen Studio");
    expect(state.myPermissions).toContain("post:schedule");
    expect(state.myPermissions).not.toContain("billing:view");
    expect(state.posts).toHaveLength(5);
  });

  it("computes proration for the days left in the period and refuses non-upgrades", () => {
    const p = previewProration("starter", "pro", addDays(NOW, -12), NOW);
    expect(p.daysRemaining).toBe(18);
    expect(p.amountCents).toBe(1800);
    expect(p.explanation).toContain("$18.00");
    expect(() => previewProration("starter", "starter", NOW, NOW)).toThrow(AppError);
    expect(() => previewProration("pro", "starter", NOW, NOW)).toThrow(AppError);
  });

  it("refuses scheduling past the plan quota, notifies, then lets the upgrade unblock it", async () => {
    const scheduled = await schedulePost(store.db, cleo, "p_draft", addDays(NOW, 1), NOW);
    expect(scheduled.status).toBe("scheduled");
    expect((await usage(store.db, "w_lumen", NOW)).postsUsed).toBe(5);

    const extra = await createPost(
      store.db,
      cleo,
      {
        title: "Weekend teaser",
        brief: "Weekend teaser",
        caption: "Weekend teaser",
        channelIds: ["ch_ig"],
      },
      NOW,
    );
    const blocked = await expectCode(
      () => schedulePost(store.db, cleo, extra.id, addDays(NOW, 2), NOW),
      "QUOTA_REACHED",
    );
    expect(blocked.message).toContain("Starter plan allows 5");
    const quotaMsgs = async () =>
      store.db
        .select()
        .from(notifications)
        .where(and(eq(notifications.event, "quota_reached"), eq(notifications.channel, "in_app")));
    expect((await quotaMsgs()).map((n) => n.memberId).sort()).toEqual(["m_aisha", "m_cleo"]);

    await expectCode(
      () => schedulePost(store.db, cleo, extra.id, addDays(NOW, 2), NOW),
      "QUOTA_REACHED",
    );
    expect(await quotaMsgs()).toHaveLength(2);

    await expectCode(() => connectChannel(store.db, ben, "ch_li", NOW), "QUOTA_REACHED");

    // Billing: only owners can view or manage; the plan changes only when the paid webhook lands.
    await expectCode(() => billingView(store.db, cleo, NOW), "FORBIDDEN");
    const view = await billingView(store.db, ben, NOW);
    expect(view.plan.id).toBe("starter");
    expect(view.upgrades[0].amountCents).toBe(1800);
    await expectCode(() => changePlan(store.db, ben, "pro", NOW), "FORBIDDEN");

    const invoice = await changePlan(store.db, aisha, "pro", NOW);
    expect(invoice.status).toBe("due");
    expect(invoice.amountCents).toBe(1800);
    expect((await billingView(store.db, aisha, NOW)).plan.id).toBe("starter");

    const paid = await deliverInvoicePaid(store.db, aisha, invoice.id, null, NOW);
    expect(paid.applied).toBe(true);
    expect(paid.plan).toBe("pro");
    expect((await billingView(store.db, aisha, NOW)).plan.id).toBe("pro");

    const replay = await deliverInvoicePaid(store.db, aisha, invoice.id, null, NOW);
    expect(replay.applied).toBe(false);
    expect(replay.duplicate).toBe(true);
    const otherEvent = await deliverInvoicePaid(store.db, aisha, invoice.id, "evt_other_route", NOW);
    expect(otherEvent.applied).toBe(false);
    const billing = await billingView(store.db, aisha, NOW);
    expect(billing.events).toHaveLength(1);
    expect((await usage(store.db, "w_lumen", NOW)).postsLimit).toBe(30);
    const receipts = await store.db
      .select()
      .from(notifications)
      .where(and(eq(notifications.event, "billing_receipt"), eq(notifications.memberId, "m_aisha")));
    expect(
      receipts.some((n) => n.dedupeKey.includes(`invoice:${invoice.id}`) && n.channel === "email"),
    ).toBe(true);

    const nowAllowed = await schedulePost(store.db, cleo, extra.id, addDays(NOW, 2), NOW);
    expect(nowAllowed.status).toBe("scheduled");
  });

  it("enforces channel permissions and the channel entitlement", async () => {
    await expectCode(() => connectChannel(store.db, cleo, "ch_li", NOW), "FORBIDDEN");
    const connected = await connectChannel(store.db, ben, "ch_li", NOW);
    expect(connected.connected).toBe(true);
    expect(connected.platform).toBe("linkedin");
  });

  it("enforces ownership and role on post mutations", async () => {
    await expectCode(
      () =>
        createPost(
          store.db,
          dev,
          { title: "Nope", brief: "", caption: "", channelIds: ["ch_ig"] },
          NOW,
        ),
      "FORBIDDEN",
    );
    const bensDraft = await createPost(
      store.db,
      ben,
      { title: "Ben's launch note", brief: "Note", caption: "Note", channelIds: ["ch_ig"] },
      NOW,
    );
    await expectCode(
      () => schedulePost(store.db, cleo, bensDraft.id, addDays(NOW, 3), NOW),
      "FORBIDDEN",
    );
    const bensScheduled = await schedulePost(store.db, ben, bensDraft.id, addDays(NOW, 3), NOW);
    expect(bensScheduled.status).toBe("scheduled");
  });

  it("keeps workspaces isolated", async () => {
    const north = await stateView(store.db, nora, NOW);
    expect(north.workspace.id).toBe("w_north");
    expect(north.posts).toHaveLength(0);
    await expectCode(() => schedulePost(store.db, nora, "p_draft", addDays(NOW, 1), NOW), "NOT_FOUND");
  });

  it("runs the due pipeline with a retry, then is idempotent", async () => {
    await expectCode(() => runDue(store.db, cleo, NOW), "FORBIDDEN");

    const pass1 = await runDue(store.db, ben, NOW);
    expect(pass1.duePosts).toBe(1);
    expect(pass1.published.map((p) => `${p.postId}:${p.platform}:${p.attempt}`)).toEqual([
      "p_due:instagram:1",
    ]);
    expect(pass1.retrying.map((p) => `${p.postId}:${p.platform}:${p.attempt}`)).toEqual([
      "p_due:x:1",
    ]);
    expect(pass1.completedPosts).toEqual([]);

    const pass2 = await runDue(store.db, ben, NOW);
    expect(pass2.published.map((p) => `${p.postId}:${p.platform}:${p.attempt}`)).toEqual([
      "p_due:x:2",
    ]);
    expect(pass2.completedPosts).toEqual(["p_due"]);

    const before = (await store.db.select().from(jobRuns)).length;
    const pass3 = await runDue(store.db, ben, NOW);
    expect(pass3.duePosts).toBe(0);
    expect(pass3.published).toEqual([]);
    expect(pass3.message).toContain("Nothing due");
    expect((await store.db.select().from(jobRuns)).length).toBe(before);

    const state = await stateView(store.db, cleo, NOW);
    const due = state.posts.find((p) => p.id === "p_due");
    expect(due?.status).toBe("published");
    expect(due?.targets.map((t) => `${t.platform}:${t.status}:${t.attempts}`).sort()).toEqual([
      "instagram:published:1",
      "x:published:2",
    ]);
  });

  it("marks a target failed after the last attempt and notifies the team once", async () => {
    expect(simulatedFailure("x", 1)).toContain("429");
    expect(simulatedFailure("x", 2)).toBeNull();
    expect(simulatedFailure("instagram", 1)).toBeNull();
    expect(simulatedFailure("linkedin", 1)).toContain("revoked");
    expect(simulatedFailure("linkedin", 3)).toContain("revoked");

    const soon = new Date(NOW.getTime() + 60_000);
    await store.db.run(
      sql`INSERT INTO posts (id, workspace_id, author_id, title, brief, caption, status, scheduled_for, created_at, month_key)
          VALUES ('p_fail', 'w_lumen', 'm_cleo', 'Permanent failure', '', 'caption', 'scheduled', ${soon.getTime()}, ${NOW.getTime()}, ${monthKey(NOW)})`,
    );
    await store.db.run(
      sql`INSERT INTO post_targets (id, post_id, channel_id, platform, status, attempts, last_error)
          VALUES ('t_fail_li', 'p_fail', 'ch_li', 'linkedin', 'pending', 0, NULL)`,
    );
    const pass1 = await runDue(store.db, ben, soon);
    expect(pass1.retrying.map((f) => `${f.postId}:${f.platform}:${f.attempt}`)).toEqual([
      "p_fail:linkedin:1",
    ]);
    const pass2 = await runDue(store.db, ben, soon);
    expect(pass2.retrying.map((f) => `${f.postId}:${f.platform}:${f.attempt}`)).toEqual([
      "p_fail:linkedin:2",
    ]);
    const pass3 = await runDue(store.db, ben, soon);
    expect(pass3.failed.map((f) => `${f.postId}:${f.platform}:${f.attempt}`)).toEqual([
      "p_fail:linkedin:3",
    ]);
    const view = await stateView(store.db, ben, soon);
    const failedPost = view.posts.find((p) => p.id === "p_fail");
    expect(failedPost?.status).toBe("failed");
    expect(failedPost?.targets[0].status).toBe("failed");

    const before = (
      await store.db.select().from(notifications).where(eq(notifications.event, "post_failed"))
    ).length;
    expect(before).toBeGreaterThan(0);
    const pass4 = await runDue(store.db, ben, soon);
    expect(pass4.failed).toEqual([]);
    const after = (
      await store.db.select().from(notifications).where(eq(notifications.event, "post_failed"))
    ).length;
    expect(after).toBe(before);
  });

  it("routes notifications by role and per-member preferences, with dedupe", async () => {
    const cleoView = await notificationsView(store.db, cleo);
    const publishedBefore = cleoView.inbox.filter((n) => n.event === "post_published").length;
    expect(publishedBefore).toBeGreaterThan(0);

    await updateNotificationPref(store.db, cleo, "post_published", true, true);
    const post = await createPost(
      store.db,
      cleo,
      { title: "Pref test", brief: "brief", caption: "caption", channelIds: ["ch_ig"] },
      NOW,
    );
    await schedulePost(store.db, cleo, post.id, new Date(NOW.getTime() - 1000), NOW);
    await runDue(store.db, ben, NOW);
    const after = await notificationsView(store.db, cleo);
    expect(after.inbox.filter((n) => n.event === "post_published").length).toBe(
      publishedBefore + 1,
    );
    const emails = after.deliveryLog.filter((n) => n.title.includes("Pref test"));
    expect(emails).toHaveLength(1);
    expect(emails[0].status).toContain("simulated");

    await updateNotificationPref(store.db, cleo, "post_published", false, false);
    const aishaBefore = (await notificationsView(store.db, aisha)).inbox.length;
    const post2 = await createPost(
      store.db,
      cleo,
      { title: "Pref off test", brief: "brief", caption: "caption", channelIds: ["ch_ig"] },
      NOW,
    );
    await schedulePost(store.db, cleo, post2.id, new Date(NOW.getTime() - 1000), NOW);
    await runDue(store.db, ben, NOW);
    const aishaAfter = await notificationsView(store.db, aisha);
    expect(aishaAfter.inbox.length).toBe(aishaBefore + 1);
    const cleoAfter = await notificationsView(store.db, cleo);
    expect(cleoAfter.inbox.some((n) => n.title.includes("Pref off test"))).toBe(false);

    const marked = await import("../lib/notifications").then((m) =>
      m.markNotificationsRead(store.db, cleo),
    );
    expect(marked).toBe(true);
    expect((await notificationsView(store.db, cleo)).unread).toBe(0);
  });
});
