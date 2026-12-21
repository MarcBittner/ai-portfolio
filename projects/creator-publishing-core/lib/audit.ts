import { desc, eq } from "drizzle-orm";
import type { Db } from "./db";
import { auditLog } from "./schema";

export async function logAudit(
  db: Db,
  workspaceId: string,
  memberId: string | null,
  action: string,
  detail: string,
  now: Date,
): Promise<void> {
  await db.insert(auditLog).values({ workspaceId, memberId, action, detail, createdAt: now });
}

export async function recentAudit(db: Db, workspaceId: string, limit = 30) {
  return db
    .select()
    .from(auditLog)
    .where(eq(auditLog.workspaceId, workspaceId))
    .orderBy(desc(auditLog.id))
    .limit(limit);
}
