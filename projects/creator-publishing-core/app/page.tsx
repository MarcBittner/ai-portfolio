"use client";

import { useApolloClient, useMutation, useQuery } from "@apollo/client";
import * as Switch from "@radix-ui/react-switch";
import * as Tabs from "@radix-ui/react-tabs";
import { useCallback, useEffect, useState } from "react";
import { MobileScreen } from "../components/MobileScreen";
import {
  BILLING,
  CHANGE_PLAN,
  CONNECT_CHANNEL,
  CREATE_POST,
  DELIVER_WEBHOOK,
  DEMO_MEMBERS,
  DRAFT_CAPTION,
  errText,
  fmtTime,
  fmtUsd,
  MARK_READ,
  MATRIX,
  ME,
  NOTIFICATIONS,
  RESET_DEMO,
  ROLE_LABELS,
  ROLE_SUMMARIES,
  RUN_DUE,
  SCHEDULE_POST,
  SIGN_IN,
  SIGN_OUT,
  sortPosts,
  STATE,
  UPDATE_PREF,
  type Banner,
  type Billing,
  type Invoice,
  type MemberLite,
  type NotificationsData,
  type PostLite,
  type Pref,
  type RunResult,
  type State,
} from "./queries";

const PERMISSION_ORDER = [
  "post:create",
  "post:edit",
  "post:schedule",
  "post:publish",
  "channel:connect",
  "billing:view",
  "billing:manage",
  "member:manage",
  "notifications:manage_own",
  "activity:view",
];

const STATUS_TONE: Record<string, string> = {
  draft: "bg-amber-100 text-amber-900",
  scheduled: "bg-emerald-100 text-emerald-900",
  published: "bg-blue-100 text-blue-900",
  failed: "bg-red-100 text-red-900",
  pending: "bg-stone-100 text-stone-700",
  paid: "bg-emerald-100 text-emerald-900",
  due: "bg-amber-100 text-amber-900",
};

function Pill({ children, tone }: { children: React.ReactNode; tone?: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${tone ?? "bg-stone-100 text-stone-700"}`}
    >
      {children}
    </span>
  );
}

function BannerView({ banner }: { banner: Banner | null }) {
  if (!banner) return null;
  const tone =
    banner.kind === "error"
      ? "border-red-200 bg-red-50 text-red-900"
      : banner.kind === "ok"
        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
        : "border-stone-200 bg-white text-stone-700";
  return (
    <div className={`rounded-lg border px-4 py-2.5 text-sm ${tone}`} role="status">
      {banner.text}
    </div>
  );
}

function UsageBar({ used, limit }: { used: number; limit: number }) {
  const pct = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  const tone = pct >= 100 ? "bg-amber-600" : "bg-emerald-600";
  return (
    <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-stone-200">
      <div className={`h-full ${tone}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export default function Page() {
  const client = useApolloClient();
  const [mounted, setMounted] = useState(false);
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    setMounted(true);
    setToken(window.localStorage.getItem("cpc_token"));
  }, []);

  const handleSignedIn = useCallback(
    async (nextToken: string) => {
      window.localStorage.setItem("cpc_token", nextToken);
      await client.clearStore();
      setToken(nextToken);
    },
    [client],
  );

  const handleSignedOut = useCallback(async () => {
    window.localStorage.removeItem("cpc_token");
    await client.clearStore();
    setToken(null);
  }, [client]);

  if (!mounted) {
    return <div className="p-10 text-sm text-stone-500">Loading the demo workspace…</div>;
  }

  return token ? (
    <Workspace
      key={token}
      onSignedOut={handleSignedOut}
      onSwitch={handleSignedIn}
    />
  ) : (
    <SignIn onSignedIn={handleSignedIn} />
  );
}

function SignIn({ onSignedIn }: { onSignedIn: (token: string) => Promise<void> }) {
  const { data, loading } = useQuery<{ demoMembers: MemberLite[] }>(DEMO_MEMBERS);
  const [signIn, { loading: signing }] = useMutation<{
    signIn: { token: string; member: MemberLite };
  }>(SIGN_IN);
  const [error, setError] = useState<string | null>(null);

  async function pick(memberId: string) {
    setError(null);
    try {
      const result = await signIn({ variables: { memberId } });
      const token = result.data?.signIn.token;
      if (token) await onSignedIn(token);
    } catch (e) {
      setError(errText(e));
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-6 py-12">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-800">
        Creator publishing core · one squad, one vertical slice
      </p>
      <h1 className="mt-3 max-w-3xl text-4xl font-semibold leading-tight tracking-tight text-stone-900">
        Plan, schedule and publish creator posts — with the shared core underneath.
      </h1>
      <p className="mt-4 max-w-3xl text-base leading-relaxed text-stone-700">
        Lumen Studio is a fictional creator brand planning posts across Instagram, X, LinkedIn and
        Pinterest. Every post moves through one vertical slice: a Drizzle schema row, a GraphQL
        resolver, a React 19 web component and a React Native screen. Around that slice sits the
        shared core every surface depends on: workspace sessions, role permissions, plan
        entitlements and prorated billing webhooks, notification routing, and a retrying publish
        pipeline.
      </p>
      <p className="mt-3 max-w-3xl text-sm text-stone-600">
        One small squad owns the whole slice — schema to resolver to web to mobile — so there is no
        handoff at any boundary and every change is attributed in the activity log. Sign in as one
        of the four workspace members to see the same server checks from each role.
      </p>

      <h2 className="mt-10 text-sm font-semibold uppercase tracking-wide text-stone-500">
        Sign in to the demo workspace
      </h2>
      {loading ? <p className="mt-3 text-sm text-stone-500">Loading members…</p> : null}
      {error ? <p className="mt-3 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-800">{error}</p> : null}
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {(data?.demoMembers ?? []).map((member) => (
          <button
            key={member.id}
            type="button"
            disabled={signing}
            onClick={() => void pick(member.id)}
            className="rounded-xl border border-stone-200 bg-white p-5 text-left shadow-sm transition hover:border-stone-400 hover:shadow disabled:opacity-50"
          >
            <div className="flex items-center justify-between gap-3">
              <span className="text-base font-semibold text-stone-900">{member.name}</span>
              <Pill tone="bg-emerald-100 text-emerald-900">
                {ROLE_LABELS[member.role] ?? member.role}
              </Pill>
            </div>
            <p className="mt-2 text-sm leading-relaxed text-stone-600">
              {ROLE_SUMMARIES[member.role] ?? ""}
            </p>
            <p className="mt-3 text-xs text-stone-400">{member.email}</p>
          </button>
        ))}
      </div>
      <p className="mt-6 text-xs text-stone-500">
        Demo sessions only: no passwords, all data is fictional, and the workspace resets when the
        server restarts.
      </p>
    </main>
  );
}

function Workspace({
  onSignedOut,
  onSwitch,
}: {
  onSignedOut: () => Promise<void>;
  onSwitch: (token: string) => Promise<void>;
}) {
  const client = useApolloClient();
  const [banner, setBanner] = useState<Banner | null>(null);
  const { data: meData, loading: meLoading } = useQuery<{ me: MemberLite | null }>(ME);
  const {
    data: stateData,
    loading: stateLoading,
    error: stateError,
  } = useQuery<{ state: State }>(STATE);
  const { data: membersData } = useQuery<{ demoMembers: MemberLite[] }>(DEMO_MEMBERS);
  const [signIn] = useMutation<{ signIn: { token: string } }>(SIGN_IN);
  const [signOut] = useMutation(SIGN_OUT);
  const [resetDemo, { loading: resetting }] = useMutation(RESET_DEMO);

  const refresh = useCallback(async () => {
    await client.refetchQueries({ include: "active" });
  }, [client]);

  useEffect(() => {
    if (!meLoading && meData && meData.me === null) void onSignedOut();
  }, [meLoading, meData, onSignedOut]);

  useEffect(() => {
    if (stateError && errText(stateError).includes("UNAUTHENTICATED")) void onSignedOut();
  }, [stateError, onSignedOut]);

  const member = meData?.me ?? null;
  const state = stateData?.state;
  const members = membersData?.demoMembers ?? state?.members ?? [];

  async function switchTo(memberId: string) {
    if (!member || memberId === member.id) return;
    try {
      const result = await signIn({ variables: { memberId } });
      const token = result.data?.signIn.token;
      if (token) await onSwitch(token);
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
    }
  }

  async function handleSignOut() {
    try {
      await signOut();
    } catch {
      // The local token is cleared either way.
    }
    await onSignedOut();
  }

  async function handleReset() {
    try {
      await resetDemo();
      await onSignedOut();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
    }
  }

  if (!member || !state) {
    return (
      <div className="p-10 text-sm text-stone-500">
        {stateError ? `Workspace unavailable: ${errText(stateError)}` : "Loading workspace…"}
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-emerald-800">
              Creator publishing core
            </p>
            <h1 className="text-xl font-semibold tracking-tight text-stone-900">
              {state.workspace.name}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <label className="flex items-center gap-2 text-stone-600">
              Acting as
              <select
                aria-label="Acting as"
                value={member.id}
                onChange={(e) => void switchTo(e.target.value)}
                className="rounded-lg border border-stone-300 bg-white px-2 py-1.5 text-sm text-stone-900"
              >
                {members.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} · {ROLE_LABELS[m.role] ?? m.role}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={() => void handleReset()}
              disabled={resetting}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50 disabled:opacity-50"
            >
              Reset demo
            </button>
            <button
              type="button"
              onClick={() => void handleSignOut()}
              className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50"
            >
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-6">
        <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-stone-200 bg-white p-4">
            <p className="text-xs uppercase tracking-wide text-stone-500">Plan</p>
            <p className="mt-1 text-lg font-semibold text-stone-900">
              {state.workspace.planName}{" "}
              <span className="text-sm font-normal text-stone-500">
                {fmtUsd(state.workspace.planPriceCents)}/mo
              </span>
            </p>
          </div>
          <div className="rounded-xl border border-stone-200 bg-white p-4">
            <p className="text-xs uppercase tracking-wide text-stone-500">
              Scheduled posts this month
            </p>
            <p className="mt-1 text-lg font-semibold text-stone-900">
              {state.usage.postsUsed} / {state.usage.postsLimit}
            </p>
            <UsageBar used={state.usage.postsUsed} limit={state.usage.postsLimit} />
          </div>
          <div className="rounded-xl border border-stone-200 bg-white p-4">
            <p className="text-xs uppercase tracking-wide text-stone-500">Connected channels</p>
            <p className="mt-1 text-lg font-semibold text-stone-900">
              {state.usage.channelsUsed} / {state.usage.channelsLimit}
            </p>
            <UsageBar used={state.usage.channelsUsed} limit={state.usage.channelsLimit} />
          </div>
          <div className="rounded-xl border border-stone-200 bg-white p-4">
            <p className="text-xs uppercase tracking-wide text-stone-500">Signed in as</p>
            <p className="mt-1 text-lg font-semibold text-stone-900">{member.name}</p>
            <p className="text-xs text-stone-500">{ROLE_LABELS[member.role] ?? member.role}</p>
          </div>
        </section>

        <div className="mt-5">
          <BannerView banner={banner} />
        </div>

        <Tabs.Root defaultValue="queue" className="mt-4">
          <Tabs.List className="flex flex-wrap gap-1 border-b border-stone-200 pb-2">
            {[
              ["queue", "Queue"],
              ["permissions", "Permissions"],
              ["billing", "Billing"],
              ["notifications", "Notifications"],
              ["pipeline", "Pipeline"],
              ["mobile", "Mobile"],
            ].map(([value, label]) => (
              <Tabs.Trigger
                key={value}
                value={value}
                className="rounded-lg px-3 py-1.5 text-sm text-stone-600 hover:bg-stone-200/60 data-[state=active]:bg-stone-900 data-[state=active]:text-white"
              >
                {label}
              </Tabs.Trigger>
            ))}
          </Tabs.List>

          <Tabs.Content value="queue" className="mt-5">
            <QueueTab state={state} member={member} refresh={refresh} setBanner={setBanner} />
          </Tabs.Content>
          <Tabs.Content value="permissions" className="mt-5">
            <PermissionsTab state={state} member={member} />
          </Tabs.Content>
          <Tabs.Content value="billing" className="mt-5">
            <BillingTab state={state} member={member} refresh={refresh} setBanner={setBanner} />
          </Tabs.Content>
          <Tabs.Content value="notifications" className="mt-5">
            <NotificationsTab member={member} refresh={refresh} setBanner={setBanner} />
          </Tabs.Content>
          <Tabs.Content value="pipeline" className="mt-5">
            <PipelineTab state={state} refresh={refresh} setBanner={setBanner} />
          </Tabs.Content>
          <Tabs.Content value="mobile" className="mt-5">
            <div className="mb-3 text-center text-sm text-stone-600">
              React Native screen rendered with react-native-web — same GraphQL API, same shared
              core as the web tabs.
            </div>
            <div className="mx-auto w-[372px] overflow-hidden rounded-[2rem] border-[10px] border-stone-900 bg-white shadow-2xl">
              <div className="flex h-[640px] flex-col">
                <MobileScreen member={member} refresh={refresh} />
              </div>
            </div>
          </Tabs.Content>
        </Tabs.Root>
      </main>
    </div>
  );
}

function QueueTab({
  state,
  member,
  refresh,
  setBanner,
}: {
  state: State;
  member: MemberLite;
  refresh: () => Promise<void>;
  setBanner: (b: Banner | null) => void;
}) {
  const [draftCaption, { loading: drafting }] = useMutation<{
    draftCaption: { caption: string; source: string; note: string; limit: number };
  }>(DRAFT_CAPTION);
  const [createPost, { loading: creating }] = useMutation(CREATE_POST);
  const [schedulePost] = useMutation(SCHEDULE_POST);
  const connected = state.channels.filter((c) => c.connected);
  const platforms = [...new Set(connected.map((c) => c.platform))];
  const [title, setTitle] = useState("Weekend styling notes");
  const [brief, setBrief] = useState("Three easy weekend outfits with the new pastel set");
  const [caption, setCaption] = useState("");
  const [platform, setPlatform] = useState(platforms[0] ?? "instagram");
  const [channelIds, setChannelIds] = useState<string[]>(
    connected.length ? [connected[0].id] : [],
  );
  const [draftInfo, setDraftInfo] = useState<{ source: string; note: string } | null>(null);

  function toggleChannel(id: string) {
    setChannelIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function onDraftCaption() {
    setBanner(null);
    try {
      const result = await draftCaption({ variables: { brief, platform } });
      const draft = result.data?.draftCaption;
      if (draft) {
        setCaption(draft.caption);
        setDraftInfo({ source: draft.source, note: draft.note });
        setBanner({ kind: "info", text: `Caption drafted by: ${draft.source}` });
      }
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
    }
  }

  async function onSaveDraft() {
    setBanner(null);
    try {
      const result = await createPost({
        variables: { title, brief, caption, channelIds },
      });
      const id = (result.data?.createPost as { id?: string } | undefined)?.id;
      setBanner({
        kind: "ok",
        text: `Draft ${id ?? ""} saved for ${member.name}. A draft does not use quota until it is scheduled.`,
      });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  async function onSchedule(post: PostLite) {
    setBanner(null);
    try {
      const when = new Date(Date.now() + 60 * 60 * 1000).toISOString();
      await schedulePost({ variables: { id: post.id, scheduledFor: when } });
      setBanner({ kind: "ok", text: `Scheduled "${post.title}" for ${fmtTime(when)}.` });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  const posts = sortPosts(state.posts);

  return (
    <div className="grid gap-5 lg:grid-cols-[1.45fr_1fr]">
      <div className="space-y-5">
        <section className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Compose a post (the slice)</h2>
          <p className="mt-1 text-sm text-stone-600">
            A Drizzle row, GraphQL mutations, this React 19 component and the mobile screen all
            read and write the same resolver. A model drafts the caption through the shared
            gateway; code checks it against the channel limit and says which one answered.
          </p>
          <div className="mt-4 grid gap-3">
            <label className="grid gap-1 text-sm">
              <span className="text-stone-600">Title</span>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="rounded-lg border border-stone-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="grid gap-1 text-sm">
              <span className="text-stone-600">Brief</span>
              <input
                value={brief}
                onChange={(e) => setBrief(e.target.value)}
                className="rounded-lg border border-stone-300 px-3 py-2 text-sm"
              />
            </label>
            <div className="flex flex-wrap items-end gap-2">
              <label className="grid gap-1 text-sm">
                <span className="text-stone-600">Caption channel</span>
                <select
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  className="rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm"
                >
                  {platforms.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                onClick={() => void onDraftCaption()}
                disabled={drafting || !brief.trim()}
                className="rounded-lg border border-stone-300 px-3 py-2 text-sm hover:bg-stone-50 disabled:opacity-50"
              >
                {drafting ? "Drafting…" : "Draft caption with AI"}
              </button>
              {draftInfo ? (
                <span className="text-xs text-stone-500">
                  {draftInfo.source} — {draftInfo.note}
                </span>
              ) : null}
            </div>
            <label className="grid gap-1 text-sm">
              <span className="text-stone-600">Caption</span>
              <textarea
                value={caption}
                onChange={(e) => setCaption(e.target.value)}
                rows={2}
                className="rounded-lg border border-stone-300 px-3 py-2 text-sm"
              />
            </label>
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="text-stone-600">Channels</span>
              {connected.map((channel) => (
                <label key={channel.id} className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={channelIds.includes(channel.id)}
                    onChange={() => toggleChannel(channel.id)}
                  />
                  <span className="text-stone-700">
                    {channel.platform} ({channel.handle})
                  </span>
                </label>
              ))}
            </div>
            <div>
              <button
                type="button"
                onClick={() => void onSaveDraft()}
                disabled={creating}
                className="rounded-lg bg-stone-900 px-4 py-2 text-sm font-medium text-white hover:bg-stone-700 disabled:opacity-50"
              >
                {creating ? "Saving…" : "Save draft"}
              </button>
            </div>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-stone-900">Queue</h2>
          {posts.map((post) => (
            <article key={post.id} className="rounded-xl border border-stone-200 bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-stone-900">{post.title}</span>
                    <Pill tone={STATUS_TONE[post.status]}>{post.status}</Pill>
                  </div>
                  <p className="mt-1 text-xs text-stone-500">
                    {post.author?.name ?? "unknown"} · {post.author?.role ?? ""} ·{" "}
                    {post.status === "draft"
                      ? `created ${fmtTime(post.createdAt)}`
                      : post.status === "published"
                        ? `published ${fmtTime(post.targets.find((t) => t.publishedAt)?.publishedAt)}`
                        : `scheduled for ${fmtTime(post.scheduledFor)}`}
                  </p>
                </div>
                {post.status === "draft" ? (
                  <button
                    type="button"
                    onClick={() => void onSchedule(post)}
                    className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50"
                  >
                    Schedule in 1 hour
                  </button>
                ) : null}
              </div>
              {post.caption ? (
                <p className="mt-2 text-sm text-stone-700">{post.caption}</p>
              ) : (
                <p className="mt-2 text-sm italic text-stone-400">No caption yet.</p>
              )}
              <div className="mt-2 flex flex-wrap gap-1.5">
                {post.targets.map((t) => (
                  <span
                    key={t.id}
                    className="rounded-md bg-stone-100 px-2 py-0.5 text-xs text-stone-700"
                  >
                    {t.platform} · {t.status}
                    {t.attempts ? ` · attempt ${t.attempts}` : ""}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </section>
      </div>

      <aside className="space-y-3">
        <section className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Activity</h2>
          <p className="mt-1 text-sm text-stone-600">
            One squad owns the slice: every change, refusal and publish is recorded with who did
            it. No ticket queue, no layer handoff.
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {state.activity.slice(0, 12).map((entry) => (
              <li key={entry.id} className="border-b border-stone-100 pb-2 last:border-0">
                <span className="font-medium text-stone-800">{entry.memberName}</span>{" "}
                <span className="text-stone-500">{fmtTime(entry.createdAt)}</span>
                <p className="text-stone-700">{entry.detail}</p>
              </li>
            ))}
          </ul>
        </section>
      </aside>
    </div>
  );
}

function PermissionsTab({ state, member }: { state: State; member: MemberLite }) {
  const { data } = useQuery<{ permissionMatrix: { role: string; permissions: string[] }[] }>(
    MATRIX,
  );
  const matrix = data?.permissionMatrix ?? [];
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_1.5fr]">
      <section className="rounded-xl border border-stone-200 bg-white p-5">
        <h2 className="text-base font-semibold text-stone-900">Your role</h2>
        <p className="mt-2 text-sm text-stone-700">
          <span className="font-medium">{member.name}</span> ·{" "}
          {ROLE_LABELS[member.role] ?? member.role}
        </p>
        <p className="mt-1 text-sm text-stone-600">{ROLE_SUMMARIES[member.role] ?? ""}</p>
        <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-stone-500">
          Permissions on this token
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {state.myPermissions.map((p) => (
            <code key={p} className="mono rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-900">
              {p}
            </code>
          ))}
        </div>
        <p className="mt-4 text-sm leading-relaxed text-stone-600">
          The UI hides nothing that the API refuses. Open Billing as Cleo (creator) or Dev
          (viewer), try to schedule a draft authored by someone else as Cleo, or try to confirm an
          upgrade as Ben (manager): the resolver checks role, post ownership and workspace on the
          server and returns FORBIDDEN or QUOTA_REACHED.
        </p>
        <p className="mt-3 text-sm leading-relaxed text-stone-600">
          Every query is scoped to the member&apos;s workspace id, so a token from another
          workspace cannot read or schedule posts here.
        </p>
      </section>
      <section className="overflow-x-auto rounded-xl border border-stone-200 bg-white p-5">
        <h2 className="text-base font-semibold text-stone-900">Role matrix (server source of truth)</h2>
        <table className="mt-3 w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase tracking-wide text-stone-500">
              <th className="py-2 pr-3">Permission</th>
              {matrix.map((row) => (
                <th
                  key={row.role}
                  className={`px-2 py-2 text-center ${row.role === member.role ? "bg-amber-50 text-stone-900" : ""}`}
                >
                  {ROLE_LABELS[row.role] ?? row.role}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PERMISSION_ORDER.map((perm) => (
              <tr key={perm} className="border-t border-stone-100">
                <td className="mono py-2 pr-3 text-xs text-stone-700">{perm}</td>
                {matrix.map((row) => (
                  <td
                    key={row.role}
                    className={`px-2 py-2 text-center ${row.role === member.role ? "bg-amber-50" : ""}`}
                  >
                    {row.permissions.includes(perm) ? (
                      <span className="text-emerald-700">✓</span>
                    ) : (
                      <span className="text-stone-300">–</span>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function BillingTab({
  state,
  refresh,
  setBanner,
}: {
  state: State;
  member: MemberLite;
  refresh: () => Promise<void>;
  setBanner: (b: Banner | null) => void;
}) {
  const { data, loading, error } = useQuery<{ billing: Billing }>(BILLING);
  const [changePlan, { loading: upgrading }] = useMutation<{
    changePlan: { id: string; status: string; amountCents: number };
  }>(CHANGE_PLAN);
  const [deliverWebhook] = useMutation<{
    deliverInvoicePaid: {
      applied: boolean;
      duplicate: boolean;
      eventId: string;
      plan: string;
      notifications: number;
      message: string;
    };
  }>(DELIVER_WEBHOOK);
  const [connectChannel] = useMutation<{
    connectChannel: { platform: string; connected: boolean };
  }>(CONNECT_CHANNEL);

  async function onUpgrade(plan: string) {
    setBanner(null);
    try {
      const result = await changePlan({ variables: { plan } });
      const invoice = result.data?.changePlan;
      setBanner({
        kind: "ok",
        text: invoice
          ? `Invoice ${invoice.id} opened for ${fmtUsd(invoice.amountCents)} (${invoice.status}). Creating it does not change the plan; deliver invoice.paid to apply it.`
          : "Invoice opened.",
      });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  async function onDeliver(invoice: Invoice, replay: boolean) {
    setBanner(null);
    try {
      const result = await deliverWebhook({
        variables: {
          invoiceId: invoice.id,
          eventId: replay ? invoice.webhookEventId : null,
        },
      });
      const w = result.data?.deliverInvoicePaid;
      if (w) {
        setBanner({
          kind: w.applied ? "ok" : "info",
          text: `${w.message} applied=${String(w.applied)}, duplicate=${String(w.duplicate)}, notifications=${w.notifications}, plan=${w.plan}`,
        });
      }
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  async function onConnect(id: string) {
    setBanner(null);
    try {
      const result = await connectChannel({ variables: { id } });
      setBanner({
        kind: "ok",
        text: `Connected ${result.data?.connectChannel.platform}.`,
      });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  if (error) {
    return (
      <section className="rounded-xl border border-amber-200 bg-amber-50 p-5">
        <h2 className="text-base font-semibold text-amber-950">Billing is gated by the server</h2>
        <p className="mt-2 text-sm text-amber-900">{errText(error)}</p>
        <p className="mt-2 text-sm text-amber-800">
          Switch to Aisha (owner) or Ben (manager) in the “Acting as” menu to view billing. Only
          the owner can confirm an upgrade.
        </p>
      </section>
    );
  }
  if (loading || !data) {
    return <p className="text-sm text-stone-500">Loading billing…</p>;
  }
  const billing = data.billing;
  const disconnected = state.channels.filter((c) => !c.connected);
  return (
    <div className="space-y-5">
      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <p className="text-xs uppercase tracking-wide text-stone-500">Current plan</p>
          <p className="mt-1 text-2xl font-semibold text-stone-900">{billing.plan.name}</p>
          <p className="text-sm text-stone-500">{fmtUsd(billing.plan.priceCents)}/mo</p>
          <p className="mt-3 text-sm text-stone-600">
            {billing.plan.channels} channels · {billing.plan.postsPerMonth} scheduled posts/mo ·{" "}
            {billing.plan.seats} seats
          </p>
        </div>
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <p className="text-xs uppercase tracking-wide text-stone-500">Usage this month</p>
          <p className="mt-1 text-sm text-stone-800">
            Scheduled posts: {billing.usage.postsUsed} / {billing.usage.postsLimit}
          </p>
          <UsageBar used={billing.usage.postsUsed} limit={billing.usage.postsLimit} />
          <p className="mt-3 text-sm text-stone-800">
            Connected channels: {billing.usage.channelsUsed} / {billing.usage.channelsLimit}
          </p>
          <UsageBar used={billing.usage.channelsUsed} limit={billing.usage.channelsLimit} />
        </div>
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <p className="text-xs uppercase tracking-wide text-stone-500">Channels</p>
          <ul className="mt-2 space-y-1 text-sm">
            {state.channels.map((c) => (
              <li key={c.id} className="flex items-center justify-between gap-2">
                <span className="text-stone-700">
                  {c.platform} · {c.handle}
                </span>
                {c.connected ? (
                  <span className="text-xs text-emerald-700">connected</span>
                ) : (
                  <button
                    type="button"
                    onClick={() => void onConnect(c.id)}
                    className="rounded-md border border-stone-300 px-2 py-1 text-xs hover:bg-stone-50"
                  >
                    Connect
                  </button>
                )}
              </li>
            ))}
          </ul>
          {disconnected.length > 0 ? (
            <p className="mt-2 text-xs text-stone-500">
              Connecting checks channel:connect and the plan&apos;s channel limit.
            </p>
          ) : null}
        </div>
      </section>

      <section className="rounded-xl border border-stone-200 bg-white p-5">
        <h2 className="text-base font-semibold text-stone-900">Upgrade (prorated for the days left)</h2>
        <p className="mt-1 text-sm text-stone-600">
          A Stripe-style path: opening an invoice does not change the plan. Only the invoice.paid
          webhook applies it, once per event id.
        </p>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {billing.upgrades.map((upg) => (
            <div key={upg.toPlan} className="rounded-lg border border-stone-200 p-4">
              <div className="flex items-center justify-between">
                <span className="font-medium text-stone-900">Switch to {upg.toPlan}</span>
                <span className="text-sm font-semibold text-stone-900">
                  {fmtUsd(upg.amountCents)} due now
                </span>
              </div>
              <p className="mt-1 text-sm text-stone-600">{upg.explanation}</p>
              <button
                type="button"
                onClick={() => void onUpgrade(upg.toPlan)}
                disabled={upgrading}
                className="mt-3 rounded-lg bg-stone-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-stone-700 disabled:opacity-50"
              >
                Create upgrade invoice for {upg.toPlan}
              </button>
            </div>
          ))}
          {billing.upgrades.length === 0 ? (
            <p className="text-sm text-stone-600">This workspace is already on the top plan.</p>
          ) : null}
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Invoices</h2>
          {billing.invoices.length === 0 ? (
            <p className="mt-2 text-sm text-stone-500">No invoices yet.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {billing.invoices.map((inv) => (
                <li key={inv.id} className="rounded-lg border border-stone-200 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="mono text-xs text-stone-500">{inv.id}</span>
                      <p className="text-sm text-stone-800">
                        {inv.fromPlan} → {inv.toPlan} · {fmtUsd(inv.amountCents)}
                      </p>
                      <p className="text-xs text-stone-500">
                        opened {fmtTime(inv.createdAt)}
                        {inv.paidAt ? ` · paid ${fmtTime(inv.paidAt)}` : ""}
                      </p>
                    </div>
                    <Pill tone={STATUS_TONE[inv.status]}>{inv.status}</Pill>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {inv.status === "due" ? (
                      <button
                        type="button"
                        onClick={() => void onDeliver(inv, false)}
                        className="rounded-lg bg-stone-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-stone-700"
                      >
                        Deliver invoice.paid webhook
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void onDeliver(inv, true)}
                        className="rounded-lg border border-stone-300 px-3 py-1.5 text-xs hover:bg-stone-50"
                      >
                        Redeliver same event id ({inv.webhookEventId})
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Webhook event log</h2>
          <p className="mt-1 text-sm text-stone-600">
            Event ids are primary keys in billing_events. Delivering the same event twice changes
            nothing the second time.
          </p>
          {billing.events.length === 0 ? (
            <p className="mt-2 text-sm text-stone-500">No events processed yet.</p>
          ) : (
            <ul className="mt-3 space-y-2 text-sm">
              {billing.events.map((ev) => (
                <li key={ev.id} className="rounded-lg bg-stone-50 p-2">
                  <span className="mono text-xs text-stone-800">{ev.id}</span>
                  <p className="text-xs text-stone-500">
                    {ev.type} · {fmtTime(ev.receivedAt)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}

function NotificationsTab({
  member,
  refresh,
  setBanner,
}: {
  member: MemberLite;
  refresh: () => Promise<void>;
  setBanner: (b: Banner | null) => void;
}) {
  const { data, loading, error, refetch } = useQuery<{ notifications: NotificationsData }>(
    NOTIFICATIONS,
  );
  const [updatePref] = useMutation(UPDATE_PREF);
  const [markRead] = useMutation(MARK_READ);

  async function toggle(pref: Pref, field: "inApp" | "email", value: boolean) {
    setBanner(null);
    const next = { inApp: pref.inApp, email: pref.email, [field]: value };
    try {
      await updatePref({
        variables: { event: pref.event, inApp: next.inApp, email: next.email },
      });
      setBanner({
        kind: "ok",
        text: `${pref.event} for ${member.name}: in-app ${next.inApp ? "on" : "off"}, email ${next.email ? "on" : "off"}.`,
      });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
    }
  }

  async function onMarkRead() {
    setBanner(null);
    try {
      await markRead();
      await refresh();
      await refetch();
      setBanner({ kind: "ok", text: `Marked in-app notifications read for ${member.name}.` });
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
    }
  }

  if (error) {
    return <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">{errText(error)}</p>;
  }
  if (loading || !data) return <p className="text-sm text-stone-500">Loading notifications…</p>;
  const n = data.notifications;
  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-stone-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-stone-900">
              In-app inbox for {member.name}
            </h2>
            <p className="text-sm text-stone-600">
              {n.unread} unread · routed by role, filtered by this member&apos;s preferences.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void onMarkRead()}
            className="rounded-lg border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50"
          >
            Mark all read
          </button>
        </div>
        {n.inbox.length === 0 ? (
          <p className="mt-3 text-sm text-stone-500">No in-app notifications for this member yet.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {n.inbox.map((item) => (
              <li
                key={item.id}
                className={`rounded-lg border p-3 ${item.read ? "border-stone-200 bg-white" : "border-emerald-200 bg-emerald-50/40"}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-stone-900">{item.title}</span>
                  <span className="mono text-xs text-stone-500">{item.event}</span>
                </div>
                <p className="mt-1 text-sm text-stone-700">{item.body}</p>
                <p className="mt-1 text-xs text-stone-400">
                  {fmtTime(item.createdAt)} · {item.read ? "read" : "unread"}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="grid gap-5 lg:grid-cols-[1fr_1.2fr]">
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Preferences for {member.name}</h2>
          <p className="mt-1 text-sm text-stone-600">
            Per member, per event. Turn email on for post_published, publish a post, and the
            delivery log below gains a row (email delivery is simulated — nothing is sent).
          </p>
          <div className="mt-3 space-y-2">
            {n.prefs.map((pref) => (
              <div
                key={pref.event}
                className="grid grid-cols-[1fr_auto_auto] items-center gap-3 rounded-lg border border-stone-200 px-3 py-2 text-sm"
              >
                <span className="mono text-xs text-stone-700">{pref.event}</span>
                <label className="flex items-center gap-1.5 text-xs text-stone-600">
                  <Switch.Root
                    checked={pref.inApp}
                    onCheckedChange={(v) => void toggle(pref, "inApp", v)}
                    className="relative h-5 w-9 rounded-full bg-stone-300 data-[state=checked]:bg-emerald-600"
                    aria-label={`${pref.event} in-app`}
                  >
                    <Switch.Thumb className="block h-4 w-4 translate-x-0.5 rounded-full bg-white transition-transform data-[state=checked]:translate-x-[18px]" />
                  </Switch.Root>
                  in-app
                </label>
                <label className="flex items-center gap-1.5 text-xs text-stone-600">
                  <Switch.Root
                    checked={pref.email}
                    onCheckedChange={(v) => void toggle(pref, "email", v)}
                    className="relative h-5 w-9 rounded-full bg-stone-300 data-[state=checked]:bg-emerald-600"
                    aria-label={`${pref.event} email`}
                  >
                    <Switch.Thumb className="block h-4 w-4 translate-x-0.5 rounded-full bg-white transition-transform data-[state=checked]:translate-x-[18px]" />
                  </Switch.Root>
                  email
                </label>
              </div>
            ))}
          </div>
        </div>
        <div className="rounded-xl border border-stone-200 bg-white p-5">
          <h2 className="text-base font-semibold text-stone-900">Email delivery log (simulated)</h2>
          <p className="mt-1 text-sm text-stone-600">
            Recipients are chosen by role: post events go to the author plus owners and managers;
            billing receipts go to owners; quota events go to the owner and the member who hit it.
            Dedupe keys stop a repeated event from sending twice.
          </p>
          {n.deliveryLog.length === 0 ? (
            <p className="mt-3 text-sm text-stone-500">No email-channel notifications yet.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {n.deliveryLog.map((item) => (
                <li key={item.id} className="rounded-lg border border-stone-200 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-stone-900">{item.title}</span>
                    <span className="text-xs text-emerald-700">{item.status ?? "sent"}</span>
                  </div>
                  <p className="mt-1 text-sm text-stone-700">{item.body}</p>
                  <p className="mt-1 text-xs text-stone-500">
                    to {item.to ?? "member"} · {item.event} · {fmtTime(item.createdAt)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}

function PipelineTab({
  state,
  refresh,
  setBanner,
}: {
  state: State;
  refresh: () => Promise<void>;
  setBanner: (b: Banner | null) => void;
}) {
  const [runDue, { loading: running }] = useMutation<{ runDue: RunResult }>(RUN_DUE);
  const [lastRun, setLastRun] = useState<RunResult | null>(null);

  async function onRun() {
    setBanner(null);
    try {
      const result = await runDue();
      const run = result.data?.runDue ?? null;
      setLastRun(run);
      if (run) setBanner({ kind: "ok", text: run.message });
      await refresh();
    } catch (e) {
      setBanner({ kind: "error", text: errText(e) });
      await refresh();
    }
  }

  const scheduled = sortPosts(state.posts).filter((p) => p.status === "scheduled" || p.status === "failed");

  return (
    <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
      <section className="rounded-xl border border-stone-200 bg-white p-5">
        <h2 className="text-base font-semibold text-stone-900">Publish pipeline</h2>
        <p className="mt-1 text-sm leading-relaxed text-stone-600">
          The runner claims each pending (post, channel) target once through a unique
          (target_id, attempt) job run, retries transient channel failures up to 3 attempts, then
          notifies and records the outcome. The seeded post “Behind the spring drop” is due now;
          X rate-limits its first attempt on purpose (simulated), so the second run completes it.
        </p>
        <button
          type="button"
          onClick={() => void onRun()}
          disabled={running}
          className="mt-4 rounded-lg bg-stone-900 px-4 py-2 text-sm font-medium text-white hover:bg-stone-700 disabled:opacity-50"
        >
          {running ? "Running…" : "Run due pipeline now"}
        </button>
        {lastRun ? (
          <div className="mt-4 rounded-lg border border-stone-200 bg-stone-50 p-4 text-sm">
            <p className="font-medium text-stone-900">Last pass</p>
            <p className="mt-1 text-stone-700">{lastRun.message}</p>
            <p className="mt-1 text-xs text-stone-500">
              due posts: {lastRun.duePosts} · skipped targets: {lastRun.skipped} · completed posts:{" "}
              {lastRun.completedPosts.join(", ") || "none"}
            </p>
            <ul className="mt-2 space-y-1 text-xs">
              {lastRun.published.map((p) => (
                <li key={`pub-${p.postId}-${p.platform}-${p.attempt}`} className="text-emerald-800">
                  published {p.title} → {p.platform} (attempt {p.attempt})
                </li>
              ))}
              {lastRun.retrying.map((p) => (
                <li key={`ret-${p.postId}-${p.platform}-${p.attempt}`} className="text-amber-800">
                  retrying {p.title} → {p.platform} (attempt {p.attempt}): {p.error}
                </li>
              ))}
              {lastRun.failed.map((p) => (
                <li key={`fail-${p.postId}-${p.platform}-${p.attempt}`} className="text-red-800">
                  failed {p.title} → {p.platform} (attempt {p.attempt}): {p.error}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      <section className="rounded-xl border border-stone-200 bg-white p-5">
        <h2 className="text-base font-semibold text-stone-900">Scheduled and failed posts</h2>
        <ul className="mt-3 space-y-3">
          {scheduled.map((post) => (
            <li key={post.id} className="rounded-lg border border-stone-200 p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-stone-900">{post.title}</span>
                <Pill tone={STATUS_TONE[post.status]}>{post.status}</Pill>
              </div>
              <p className="text-xs text-stone-500">for {fmtTime(post.scheduledFor)}</p>
              <ul className="mt-1 space-y-1 text-xs">
                {post.targets.map((t) => (
                  <li key={t.id} className="text-stone-700">
                    {t.platform}: {t.status} · attempts {t.attempts}
                    {t.lastError ? ` · ${t.lastError}` : ""}
                  </li>
                ))}
              </ul>
            </li>
          ))}
          {scheduled.length === 0 ? (
            <li className="text-sm text-stone-500">No scheduled posts.</li>
          ) : null}
        </ul>
        <p className="mt-4 text-xs text-stone-500">
          Pressing the button again after a pass publishes nothing new: completed posts leave the
          due list and a claimed attempt cannot be inserted twice.
        </p>
      </section>
    </div>
  );
}
