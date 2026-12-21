import { ApolloServer } from "@apollo/server";
import { makeExecutableSchema } from "@graphql-tools/schema";
import { GraphQLError } from "graphql";
import { demoMembers, signIn, signOut } from "./auth";
import {
  billingView,
  changePlan,
  connectChannel,
  deliverInvoicePaid,
  workspaceRow,
} from "./billing";
import { draftCaption, isPlatform } from "./captions";
import { requireMember, type Context } from "./context";
import { resetStore } from "./db";
import { AppError } from "./errors";
import { gateway } from "./llm";
import {
  markNotificationsRead,
  notificationsView,
  updateNotificationPref,
} from "./notifications";
import { roleMatrix } from "./permissions";
import { createPost, schedulePost, stateView } from "./posts";
import { runDue } from "./scheduler";

export const typeDefs = /* GraphQL */ `
  type Member {
    id: ID!
    workspaceId: ID!
    name: String!
    email: String!
    role: String!
  }

  type SignInResult {
    token: String!
    member: Member!
  }

  type Channel {
    id: ID!
    platform: String!
    handle: String!
    connected: Boolean!
  }

  type PostTarget {
    id: ID!
    channelId: ID!
    platform: String!
    status: String!
    attempts: Int!
    lastError: String
    publishedAt: String
  }

  type Post {
    id: ID!
    workspaceId: ID!
    title: String!
    brief: String!
    caption: String!
    status: String!
    scheduledFor: String
    createdAt: String!
    monthKey: String!
    author: Member
    targets: [PostTarget!]!
  }

  type Usage {
    month: String!
    postsUsed: Int!
    postsLimit: Int!
    channelsUsed: Int!
    channelsLimit: Int!
    seatsUsed: Int!
    seatsLimit: Int!
  }

  type Workspace {
    id: ID!
    name: String!
    plan: String!
    planName: String!
    planPriceCents: Int!
    planStartedAt: String!
  }

  type ActivityEntry {
    id: ID!
    memberId: String
    memberName: String!
    action: String!
    detail: String!
    createdAt: String!
  }

  type WorkspaceState {
    workspace: Workspace!
    usage: Usage!
    channels: [Channel!]!
    members: [Member!]!
    myPermissions: [String!]!
    posts: [Post!]!
    activity: [ActivityEntry!]!
  }

  type Plan {
    id: String!
    name: String!
    priceCents: Int!
    channels: Int!
    postsPerMonth: Int!
    seats: Int!
    approvals: Boolean!
  }

  type Proration {
    fromPlan: String!
    toPlan: String!
    daysElapsed: Int!
    daysRemaining: Int!
    periodDays: Int!
    amountCents: Int!
    explanation: String!
  }

  type Invoice {
    id: ID!
    workspaceId: ID!
    fromPlan: String!
    toPlan: String!
    amountCents: Int!
    status: String!
    createdAt: String!
    paidAt: String
    webhookEventId: String!
  }

  type BillingEvent {
    id: ID!
    type: String!
    workspaceId: ID!
    payload: String!
    receivedAt: String!
  }

  type BillingView {
    workspaceId: ID!
    plan: Plan!
    planStartedAt: String!
    usage: Usage!
    plans: [Plan!]!
    upgrades: [Proration!]!
    invoices: [Invoice!]!
    events: [BillingEvent!]!
  }

  type Notification {
    id: ID!
    event: String!
    title: String!
    body: String!
    channel: String!
    read: Boolean!
    dedupeKey: String!
    createdAt: String!
    to: String
    status: String
  }

  type NotificationPref {
    event: String!
    inApp: Boolean!
    email: Boolean!
  }

  type NotificationsView {
    inbox: [Notification!]!
    deliveryLog: [Notification!]!
    unread: Int!
    events: [String!]!
    prefs: [NotificationPref!]!
  }

  type RunItem {
    postId: ID!
    title: String!
    platform: String!
    attempt: Int!
    error: String
  }

  type RunResult {
    duePosts: Int!
    published: [RunItem!]!
    retrying: [RunItem!]!
    failed: [RunItem!]!
    completedPosts: [ID!]!
    skipped: Int!
    message: String!
  }

  type WebhookResult {
    applied: Boolean!
    duplicate: Boolean!
    eventId: String!
    plan: String!
    notifications: Int!
    message: String!
  }

  type RoleRow {
    role: String!
    permissions: [String!]!
  }

  type CaptionDraft {
    caption: String!
    platform: String!
    limit: Int!
    source: String!
    modelTier: String
    note: String!
  }

  type Query {
    demoMembers: [Member!]!
    me: Member
    state: WorkspaceState!
    billing: BillingView!
    notifications: NotificationsView!
    permissionMatrix: [RoleRow!]!
  }

  type Mutation {
    signIn(memberId: String!): SignInResult!
    signOut: Boolean!
    draftCaption(brief: String!, platform: String!): CaptionDraft!
    createPost(title: String!, brief: String!, caption: String!, channelIds: [String!]!): Post!
    schedulePost(id: ID!, scheduledFor: String!): Post!
    runDue: RunResult!
    connectChannel(id: ID!): Channel!
    changePlan(plan: String!): Invoice!
    deliverInvoicePaid(invoiceId: ID!, eventId: String): WebhookResult!
    updateNotificationPref(event: String!, inApp: Boolean!, email: Boolean!): NotificationPref!
    markNotificationsRead: Boolean!
    resetDemo: Boolean!
  }
`;

type Resolver<P, A, R> = (parent: P, args: A, ctx: Context) => Promise<R>;

function wrap<P, A, R>(fn: Resolver<P, A, R>): Resolver<P, A, R> {
  return async (parent, args, ctx) => {
    try {
      return await fn(parent, args, ctx);
    } catch (error) {
      if (error instanceof AppError) {
        throw new GraphQLError(error.message, { extensions: { code: error.code } });
      }
      throw error;
    }
  };
}

export const resolvers = {
  Query: {
    demoMembers: wrap((_p, _a, ctx) => demoMembers(ctx.db)),
    me: wrap(async (_p, _a, ctx) => ctx.member),
    state: wrap(async (_p, _a, ctx) => {
      const member = requireMember(ctx);
      return stateView(ctx.db, member, ctx.now);
    }),
    billing: wrap(async (_p, _a, ctx) => {
      const member = requireMember(ctx);
      return billingView(ctx.db, member, ctx.now);
    }),
    notifications: wrap(async (_p, _a, ctx) => {
      const member = requireMember(ctx);
      return notificationsView(ctx.db, member);
    }),
    permissionMatrix: wrap(async (_p, _a, ctx) => {
      requireMember(ctx);
      return roleMatrix();
    }),
  },
  Mutation: {
    signIn: wrap(async (_p, args: { memberId: string }, ctx) => {
      return signIn(ctx.db, args.memberId, ctx.now);
    }),
    signOut: wrap(async (_p, _a, ctx) => signOut(ctx.db, ctx.token)),
    draftCaption: wrap(
      async (_p, args: { brief: string; platform: string }, ctx) => {
        requireMember(ctx);
        if (!isPlatform(args.platform)) {
          throw new AppError("BAD_INPUT", `Unknown platform "${args.platform}".`);
        }
        const brief = args.brief.trim();
        if (!brief) throw new AppError("BAD_INPUT", "Write a short brief before drafting a caption.");
        return draftCaption(brief, args.platform, gateway());
      },
    ),
    createPost: wrap(
      async (
        _p,
        args: { title: string; brief: string; caption: string; channelIds: string[] },
        ctx,
      ) => {
        const member = requireMember(ctx);
        return createPost(ctx.db, member, args, ctx.now);
      },
    ),
    schedulePost: wrap(
      async (_p, args: { id: string; scheduledFor: string }, ctx) => {
        const member = requireMember(ctx);
        const when = new Date(args.scheduledFor);
        return schedulePost(ctx.db, member, args.id, when, ctx.now);
      },
    ),
    runDue: wrap(async (_p, _a, ctx) => {
      const member = requireMember(ctx);
      return runDue(ctx.db, member, ctx.now);
    }),
    connectChannel: wrap(async (_p, args: { id: string }, ctx) => {
      const member = requireMember(ctx);
      return connectChannel(ctx.db, member, args.id, ctx.now);
    }),
    changePlan: wrap(async (_p, args: { plan: string }, ctx) => {
      const member = requireMember(ctx);
      return changePlan(ctx.db, member, args.plan, ctx.now);
    }),
    deliverInvoicePaid: wrap(
      async (_p, args: { invoiceId: string; eventId?: string | null }, ctx) => {
        const member = requireMember(ctx);
        return deliverInvoicePaid(ctx.db, member, args.invoiceId, args.eventId ?? null, ctx.now);
      },
    ),
    updateNotificationPref: wrap(
      async (
        _p,
        args: { event: string; inApp: boolean; email: boolean },
        ctx,
      ) => {
        const member = requireMember(ctx);
        return updateNotificationPref(ctx.db, member, args.event, args.inApp, args.email);
      },
    ),
    markNotificationsRead: wrap(async (_p, _a, ctx) => {
      const member = requireMember(ctx);
      return markNotificationsRead(ctx.db, member);
    }),
    resetDemo: wrap(async (_p, _a, ctx) => {
      requireMember(ctx);
      await workspaceRow(ctx.db, ctx.member!.workspaceId);
      await resetStore({ client: ctx.client, db: ctx.db }, ctx.now);
      return true;
    }),
  },
};

let serverPromise: Promise<ApolloServer> | null = null;

export function getApollo(): Promise<ApolloServer> {
  if (!serverPromise) {
    serverPromise = (async () => {
      const schema = makeExecutableSchema({ typeDefs, resolvers });
      const server = new ApolloServer({ schema, introspection: true });
      await server.start();
      return server;
    })();
  }
  return serverPromise;
}
