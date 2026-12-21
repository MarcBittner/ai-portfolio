import type { Database } from "sql.js";
import { memberForToken, type Member } from "./auth";
import type { Db, Store } from "./db";
import { AppError } from "./errors";

export type Context = {
  db: Db;
  client: Database;
  member: Member | null;
  token: string | null;
  now: Date;
};

export async function buildContext(store: Store, token: string | null, now: Date): Promise<Context> {
  const member = await memberForToken(store.db, token, now);
  return { db: store.db, client: store.client, member, token, now };
}

export function requireMember(ctx: Context): Member {
  if (!ctx.member) throw new AppError("UNAUTHENTICATED", "Sign in to use the demo workspace.");
  return ctx.member;
}
