import { randomBytes } from "node:crypto";
import { and, eq, gt } from "drizzle-orm";
import type { Db } from "./db";
import { AppError } from "./errors";
import { members, sessions } from "./schema";
import { DEMO_WORKSPACE } from "./seed";
import { addDays } from "./time";

export type Member = typeof members.$inferSelect;

export async function signIn(db: Db, memberId: string, now: Date): Promise<{ token: string; member: Member }> {
  const [member] = await db.select().from(members).where(eq(members.id, memberId)).limit(1);
  if (!member) throw new AppError("NOT_FOUND", `No member "${memberId}" in this demo.`);
  const token = randomBytes(24).toString("hex");
  await db.insert(sessions).values({
    token,
    memberId: member.id,
    createdAt: now,
    expiresAt: addDays(now, 7),
  });
  return { token, member };
}

export async function memberForToken(
  db: Db,
  token: string | null | undefined,
  now: Date,
): Promise<Member | null> {
  if (!token) return null;
  const rows = await db
    .select({ member: members })
    .from(sessions)
    .innerJoin(members, eq(sessions.memberId, members.id))
    .where(and(eq(sessions.token, token), gt(sessions.expiresAt, now)))
    .limit(1);
  return rows[0]?.member ?? null;
}

export async function signOut(db: Db, token: string | null | undefined): Promise<boolean> {
  if (!token) return false;
  const rows = await db
    .delete(sessions)
    .where(eq(sessions.token, token))
    .returning({ token: sessions.token });
  return rows.length > 0;
}

export async function demoMembers(db: Db): Promise<Member[]> {
  return db.select().from(members).where(eq(members.workspaceId, DEMO_WORKSPACE));
}
