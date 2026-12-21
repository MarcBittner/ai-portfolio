import { gql } from "@apollo/client";

export const DEMO_MEMBERS = gql`
  query DemoMembers {
    demoMembers {
      id
      name
      role
      email
    }
  }
`;

export const ME = gql`
  query Me {
    me {
      id
      name
      role
      email
      workspaceId
    }
  }
`;

export const STATE = gql`
  query State {
    state {
      workspace {
        id
        name
        plan
        planName
        planPriceCents
        planStartedAt
      }
      usage {
        month
        postsUsed
        postsLimit
        channelsUsed
        channelsLimit
        seatsUsed
        seatsLimit
      }
      channels {
        id
        platform
        handle
        connected
      }
      members {
        id
        name
        role
        email
      }
      myPermissions
      posts {
        id
        title
        brief
        caption
        status
        scheduledFor
        createdAt
        monthKey
        author {
          id
          name
          role
        }
        targets {
          id
          platform
          status
          attempts
          lastError
          publishedAt
        }
      }
      activity {
        id
        memberName
        action
        detail
        createdAt
      }
    }
  }
`;

export const BILLING = gql`
  query Billing {
    billing {
      workspaceId
      plan {
        id
        name
        priceCents
        channels
        postsPerMonth
        seats
        approvals
      }
      planStartedAt
      usage {
        month
        postsUsed
        postsLimit
        channelsUsed
        channelsLimit
        seatsUsed
        seatsLimit
      }
      plans {
        id
        name
        priceCents
        channels
        postsPerMonth
        seats
        approvals
      }
      upgrades {
        fromPlan
        toPlan
        daysRemaining
        periodDays
        amountCents
        explanation
      }
      invoices {
        id
        fromPlan
        toPlan
        amountCents
        status
        createdAt
        paidAt
        webhookEventId
      }
      events {
        id
        type
        payload
        receivedAt
      }
    }
  }
`;

export const NOTIFICATIONS = gql`
  query Notifications {
    notifications {
      unread
      events
      prefs {
        event
        inApp
        email
      }
      inbox {
        id
        event
        title
        body
        read
        createdAt
      }
      deliveryLog {
        id
        event
        title
        body
        createdAt
        to
        status
      }
    }
  }
`;

export const MATRIX = gql`
  query Matrix {
    permissionMatrix {
      role
      permissions
    }
  }
`;

export const SIGN_IN = gql`
  mutation SignIn($memberId: String!) {
    signIn(memberId: $memberId) {
      token
      member {
        id
        name
        role
        email
      }
    }
  }
`;

export const SIGN_OUT = gql`
  mutation SignOut {
    signOut
  }
`;

export const RESET_DEMO = gql`
  mutation ResetDemo {
    resetDemo
  }
`;

export const DRAFT_CAPTION = gql`
  mutation DraftCaption($brief: String!, $platform: String!) {
    draftCaption(brief: $brief, platform: $platform) {
      caption
      platform
      limit
      source
      modelTier
      note
    }
  }
`;

export const CREATE_POST = gql`
  mutation CreatePost($title: String!, $brief: String!, $caption: String!, $channelIds: [String!]!) {
    createPost(title: $title, brief: $brief, caption: $caption, channelIds: $channelIds) {
      id
      status
    }
  }
`;

export const SCHEDULE_POST = gql`
  mutation SchedulePost($id: ID!, $scheduledFor: String!) {
    schedulePost(id: $id, scheduledFor: $scheduledFor) {
      id
      status
      scheduledFor
    }
  }
`;

export const RUN_DUE = gql`
  mutation RunDue {
    runDue {
      duePosts
      published {
        postId
        title
        platform
        attempt
      }
      retrying {
        postId
        title
        platform
        attempt
        error
      }
      failed {
        postId
        title
        platform
        attempt
        error
      }
      completedPosts
      skipped
      message
    }
  }
`;

export const CONNECT_CHANNEL = gql`
  mutation ConnectChannel($id: ID!) {
    connectChannel(id: $id) {
      id
      platform
      connected
    }
  }
`;

export const CHANGE_PLAN = gql`
  mutation ChangePlan($plan: String!) {
    changePlan(plan: $plan) {
      id
      status
      amountCents
      webhookEventId
    }
  }
`;

export const DELIVER_WEBHOOK = gql`
  mutation DeliverWebhook($invoiceId: ID!, $eventId: String) {
    deliverInvoicePaid(invoiceId: $invoiceId, eventId: $eventId) {
      applied
      duplicate
      eventId
      plan
      notifications
      message
    }
  }
`;

export const UPDATE_PREF = gql`
  mutation UpdatePref($event: String!, $inApp: Boolean!, $email: Boolean!) {
    updateNotificationPref(event: $event, inApp: $inApp, email: $email) {
      event
      inApp
      email
    }
  }
`;

export const MARK_READ = gql`
  mutation MarkRead {
    markNotificationsRead
  }
`;

export type MemberLite = { id: string; name: string; role: string; email?: string };

export type Usage = {
  month: string;
  postsUsed: number;
  postsLimit: number;
  channelsUsed: number;
  channelsLimit: number;
  seatsUsed: number;
  seatsLimit: number;
};

export type TargetLite = {
  id: string;
  platform: string;
  status: string;
  attempts: number;
  lastError: string | null;
  publishedAt: string | null;
};

export type PostLite = {
  id: string;
  title: string;
  brief: string;
  caption: string;
  status: string;
  scheduledFor: string | null;
  createdAt: string;
  monthKey: string;
  author: MemberLite | null;
  targets: TargetLite[];
};

export type State = {
  workspace: {
    id: string;
    name: string;
    plan: string;
    planName: string;
    planPriceCents: number;
    planStartedAt: string;
  };
  usage: Usage;
  channels: { id: string; platform: string; handle: string; connected: boolean }[];
  members: MemberLite[];
  myPermissions: string[];
  posts: PostLite[];
  activity: { id: string; memberName: string; action: string; detail: string; createdAt: string }[];
};

export type Plan = {
  id: string;
  name: string;
  priceCents: number;
  channels: number;
  postsPerMonth: number;
  seats: number;
  approvals: boolean;
};

export type Upgrade = {
  fromPlan: string;
  toPlan: string;
  daysRemaining: number;
  periodDays: number;
  amountCents: number;
  explanation: string;
};

export type Invoice = {
  id: string;
  fromPlan: string;
  toPlan: string;
  amountCents: number;
  status: string;
  createdAt: string;
  paidAt: string | null;
  webhookEventId: string;
};

export type Billing = {
  workspaceId: string;
  plan: Plan;
  planStartedAt: string;
  usage: Usage;
  plans: Plan[];
  upgrades: Upgrade[];
  invoices: Invoice[];
  events: { id: string; type: string; payload: string; receivedAt: string }[];
};

export type NotificationItem = {
  id: string;
  event: string;
  title: string;
  body: string;
  read: boolean;
  createdAt: string;
  to?: string | null;
  status?: string | null;
};

export type Pref = { event: string; inApp: boolean; email: boolean };

export type NotificationsData = {
  unread: number;
  events: string[];
  prefs: Pref[];
  inbox: NotificationItem[];
  deliveryLog: NotificationItem[];
};

export type RunItem = {
  postId: string;
  title: string;
  platform: string;
  attempt: number;
  error?: string | null;
};

export type RunResult = {
  duePosts: number;
  published: RunItem[];
  retrying: RunItem[];
  failed: RunItem[];
  completedPosts: string[];
  skipped: number;
  message: string;
};

export type Banner = { kind: "ok" | "error" | "info"; text: string };

export function errText(error: unknown): string {
  const e = error as {
    graphQLErrors?: { message: string; extensions?: { code?: string } }[];
    message?: string;
  };
  const g = e?.graphQLErrors?.[0];
  if (g) return g.extensions?.code ? `${g.extensions.code}: ${g.message}` : g.message;
  return e?.message ?? "Something went wrong.";
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "not scheduled";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "invalid date";
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function fmtUsd(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

export function sortPosts(posts: PostLite[]): PostLite[] {
  const weight: Record<string, number> = {
    draft: 0,
    scheduled: 1,
    published: 2,
    failed: 3,
  };
  return [...posts].sort((a, b) => {
    const wa = weight[a.status] ?? 9;
    const wb = weight[b.status] ?? 9;
    if (wa !== wb) return wa - wb;
    const ta = a.scheduledFor
      ? new Date(a.scheduledFor).getTime()
      : new Date(a.createdAt).getTime();
    const tb = b.scheduledFor
      ? new Date(b.scheduledFor).getTime()
      : new Date(b.createdAt).getTime();
    return ta - tb;
  });
}

export const ROLE_LABELS: Record<string, string> = {
  owner: "Owner",
  manager: "Manager",
  creator: "Creator",
  viewer: "Viewer",
};

export const ROLE_SUMMARIES: Record<string, string> = {
  owner: "Billing, channels, members and every post. Confirms plan upgrades.",
  manager: "Publishes, schedules, edits any post, connects channels and views billing.",
  creator: "Drafts and schedules their own posts and manages their own notifications.",
  viewer: "Reads the workspace queue and activity; every write is refused.",
};
