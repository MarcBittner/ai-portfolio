import { and, asc, eq, lte } from "drizzle-orm";
import { logAudit } from "./audit";
import type { Member } from "./auth";
import type { Db } from "./db";
import { notifyPostEvent } from "./notifications";
import { assertCan } from "./permissions";
import { jobRuns, posts, postTargets } from "./schema";

export const MAX_ATTEMPTS = 3;

export type RunResult = {
  duePosts: number;
  published: { postId: string; title: string; platform: string; attempt: number }[];
  retrying: { postId: string; title: string; platform: string; attempt: number; error: string }[];
  failed: { postId: string; title: string; platform: string; attempt: number; error: string }[];
  completedPosts: string[];
  skipped: number;
  message: string;
};

/**
 * Deterministic stand-ins for channel APIs: X rate-limits the first attempt only,
 * and LinkedIn's token is revoked so every attempt fails.
 */
export function simulatedFailure(platform: string, attempt: number): string | null {
  if (platform === "x" && attempt === 1) {
    return "channel API 429 rate limited (simulated transient failure)";
  }
  if (platform === "linkedin") {
    return "channel token revoked (simulated permanent failure)";
  }
  return null;
}

export async function runDue(db: Db, member: Member, now: Date): Promise<RunResult> {
  assertCan(member.role, "post:publish");
  const workspaceId = member.workspaceId;
  const due = await db
    .select()
    .from(posts)
    .where(
      and(
        eq(posts.workspaceId, workspaceId),
        eq(posts.status, "scheduled"),
        lte(posts.scheduledFor, now),
      ),
    )
    .orderBy(asc(posts.scheduledFor));

  const result: RunResult = {
    duePosts: due.length,
    published: [],
    retrying: [],
    failed: [],
    completedPosts: [],
    skipped: 0,
    message: "",
  };

  for (const post of due) {
    const targets = await db.select().from(postTargets).where(eq(postTargets.postId, post.id));
    for (const target of targets) {
      if (target.status !== "pending") {
        result.skipped++;
        continue;
      }
      const attempt = target.attempts + 1;
      const claimed = await db
        .insert(jobRuns)
        .values({
          workspaceId,
          postId: post.id,
          targetId: target.id,
          attempt,
          status: "claimed",
          error: null,
          startedAt: now,
        })
        .onConflictDoNothing({ target: [jobRuns.targetId, jobRuns.attempt] })
        .returning({ id: jobRuns.id });
      if (claimed.length === 0) {
        result.skipped++;
        continue;
      }
      const jobId = claimed[0].id;
      const failure = simulatedFailure(target.platform, attempt);
      if (failure) {
        if (attempt >= MAX_ATTEMPTS) {
          await db
            .update(postTargets)
            .set({ status: "failed", attempts: attempt, lastError: failure })
            .where(eq(postTargets.id, target.id));
          await db.update(jobRuns).set({ status: "failed", error: failure }).where(eq(jobRuns.id, jobId));
          result.failed.push({
            postId: post.id,
            title: post.title,
            platform: target.platform,
            attempt,
            error: failure,
          });
        } else {
          await db
            .update(postTargets)
            .set({ attempts: attempt, lastError: failure })
            .where(eq(postTargets.id, target.id));
          await db.update(jobRuns).set({ status: "retrying", error: failure }).where(eq(jobRuns.id, jobId));
          result.retrying.push({
            postId: post.id,
            title: post.title,
            platform: target.platform,
            attempt,
            error: failure,
          });
        }
      } else {
        await db
          .update(postTargets)
          .set({ status: "published", attempts: attempt, lastError: null, publishedAt: now })
          .where(eq(postTargets.id, target.id));
        await db.update(jobRuns).set({ status: "succeeded", error: null }).where(eq(jobRuns.id, jobId));
        result.published.push({
          postId: post.id,
          title: post.title,
          platform: target.platform,
          attempt,
        });
      }
    }

    const after = await db.select().from(postTargets).where(eq(postTargets.postId, post.id));
    const allPublished = after.length > 0 && after.every((t) => t.status === "published");
    const anyPending = after.some((t) => t.status === "pending");
    const anyFailed = after.some((t) => t.status === "failed");
    if (allPublished) {
      await db.update(posts).set({ status: "published" }).where(eq(posts.id, post.id));
      result.completedPosts.push(post.id);
      await logAudit(
        db,
        workspaceId,
        member.id,
        "post.published",
        `${post.title} published to ${after.map((t) => t.platform).join(", ")}.`,
        now,
      );
      await notifyPostEvent(
        db,
        workspaceId,
        "post_published",
        { id: post.id, title: post.title, authorId: post.authorId },
        `${post.title} went out to ${after.map((t) => t.platform).join(", ")}.`,
        now,
      );
    } else if (anyFailed && !anyPending) {
      await db.update(posts).set({ status: "failed" }).where(eq(posts.id, post.id));
      await logAudit(
        db,
        workspaceId,
        member.id,
        "post.failed",
        `${post.title} failed after ${MAX_ATTEMPTS} attempts.`,
        now,
      );
      await notifyPostEvent(
        db,
        workspaceId,
        "post_failed",
        { id: post.id, title: post.title, authorId: post.authorId },
        `${post.title} failed on ${after
          .filter((t) => t.status === "failed")
          .map((t) => t.platform)
          .join(", ")} after ${MAX_ATTEMPTS} attempts.`,
        now,
      );
    }
  }

  const touched = result.published.length + result.retrying.length + result.failed.length;
  result.message = touched
    ? `${result.published.length} published, ${result.retrying.length} retrying, ${result.failed.length} failed, ${result.skipped} skipped.`
    : `Nothing due to publish right now: ${due.length} scheduled post${due.length === 1 ? "" : "s"} due, no pending targets left.`;
  return result;
}
