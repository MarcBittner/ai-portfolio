import { buildSchema, graphql, GraphQLError } from "graphql";
import { desc, eq } from "drizzle-orm";
import { cancelPost, Denied, listPosts, now, planOf, PLANS, require_, schedulePost, type Who } from "./core.ts";
import { members, notifications, workspaces, type Store } from "./db.ts";

export const SDL = `
type Post { id: Int!, channel: String!, body: String!, runAt: Int!, status: String!, attempts: Int!, lastError: String, externalId: String, authorId: String! }
type Plan { id: String!, maxScheduled: Int!, channels: [String!]! }
type Member { userId: String!, role: String! }
type Workspace { id: String!, name: String!, plan: Plan!, members: [Member!]! }
type Notification { id: Int!, kind: String!, via: String!, body: String!, at: Int! }
type Query {
  workspace(id: String!): Workspace
  posts(workspaceId: String!): [Post!]!
  myNotifications: [Notification!]!
}
type Mutation {
  schedulePost(workspaceId: String!, channel: String!, body: String!, inMinutes: Int!): Post!
  cancelPost(id: Int!): Post!
}`;

export const schema = buildSchema(SDL);

export type Ctx = { store: Store; who: Who };

const guard = <T>(fn: () => Promise<T>) =>
  fn().catch((e) => {
    if (e instanceof Denied) throw new GraphQLError(e.message, { extensions: { code: e.code } });
    throw e;
  });

const root = {
  workspace: ({ id }: { id: string }, c: Ctx) =>
    guard(async () => {
      await require_(c.store.db, c.who, id, "post.view");
      const w = (await c.store.db.select().from(workspaces).where(eq(workspaces.id, id)))[0];
      const plan = await planOf(c.store.db, id);
      return {
        ...w,
        plan: { id: plan, ...PLANS[plan], channels: [...PLANS[plan].channels] },
        members: await c.store.db.select().from(members).where(eq(members.workspaceId, id)),
      };
    }),
  posts: ({ workspaceId }: { workspaceId: string }, c: Ctx) => guard(() => listPosts(c.store.db, c.who, workspaceId)),
  myNotifications: (_: unknown, c: Ctx) =>
    guard(async () => {
      if (!c.who.userId) throw new Denied("UNAUTHENTICATED", "no valid session token");
      return c.store.db.select().from(notifications).where(eq(notifications.userId, c.who.userId)).orderBy(desc(notifications.id)).limit(20);
    }),
  schedulePost: (a: { workspaceId: string; channel: string; body: string; inMinutes: number }, c: Ctx) => guard(() => schedulePost(c.store.db, c.who, a)),
  cancelPost: ({ id }: { id: number }, c: Ctx) => guard(() => cancelPost(c.store.db, c.who, id)),
};

export async function run(ctx: Ctx, query: string, variables?: Record<string, unknown>) {
  const result = await graphql({ schema, source: query, rootValue: root, contextValue: ctx, variableValues: variables });
  return { ...result, clock: await now(ctx.store.db) };
}

