"use client";

import { useMutation, useQuery } from "@apollo/client";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import {
  errText,
  MARK_READ,
  ROLE_LABELS,
  RUN_DUE,
  SCHEDULE_POST,
  sortPosts,
  STATE,
  type MemberLite,
  type RunResult,
  type State,
} from "../app/queries";
import { useState } from "react";

const STATUS_COLORS: Record<string, string> = {
  draft: "#8a6d1f",
  scheduled: "#1f5f4a",
  published: "#1d4ed8",
  failed: "#b42318",
};

export function MobileScreen({
  member,
  refresh,
}: {
  member: MemberLite;
  refresh: () => Promise<void>;
}) {
  const { data, loading } = useQuery<{ state: State }>(STATE);
  const [runDue] = useMutation<{ runDue: RunResult }>(RUN_DUE);
  const [schedulePost] = useMutation(SCHEDULE_POST);
  const [markRead] = useMutation(MARK_READ);
  const [note, setNote] = useState<string>("");
  const [failed, setFailed] = useState(false);

  const state = data?.state;
  const posts = state ? sortPosts(state.posts.filter((p) => p.author?.id === member.id)) : [];
  const workspacePosts = state ? state.posts.length : 0;

  async function act(label: string, fn: () => Promise<string>) {
    setNote("");
    try {
      const text = await fn();
      setFailed(false);
      setNote(text);
      await refresh();
    } catch (error) {
      setFailed(true);
      setNote(`${label}: ${errText(error)}`);
    }
  }

  return (
    <View style={styles.root}>
      <View style={styles.header}>
        <Text style={styles.brand}>Lumen Studio</Text>
        <Text style={styles.who}>
          {member.name} · {ROLE_LABELS[member.role] ?? member.role}
        </Text>
        {state ? (
          <Text style={styles.plan}>
            {state.workspace.planName} plan · {state.usage.postsUsed}/{state.usage.postsLimit} scheduled
          </Text>
        ) : null}
      </View>
      <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollInner}>
        <Text style={styles.section}>My queue</Text>
        {loading && !state ? <Text style={styles.muted}>Loading…</Text> : null}
        {state && posts.length === 0 ? (
          <Text style={styles.muted}>No posts authored by this member yet.</Text>
        ) : null}
        {posts.map((post) => (
          <View key={post.id} style={styles.card}>
            <View style={styles.cardHead}>
              <Text style={styles.title}>{post.title}</Text>
              <Text style={[styles.status, { color: STATUS_COLORS[post.status] ?? "#444" }]}>
                {post.status}
              </Text>
            </View>
            <Text style={styles.caption}>{post.caption || "(no caption yet)"}</Text>
            <Text style={styles.meta}>
              {post.targets.map((t) => `${t.platform} ${t.status}`).join(" · ")}
            </Text>
          </View>
        ))}

        <View style={styles.actions}>
          {posts.some((p) => p.status === "draft") ? (
            <Pressable
              accessibilityRole="button"
              style={styles.primary}
              onPress={() =>
                act("Schedule draft", async () => {
                  const draft = posts.find((p) => p.status === "draft");
                  if (!draft) return "No draft to schedule on mobile.";
                  const when = new Date(Date.now() + 60 * 60 * 1000).toISOString();
                  await schedulePost({ variables: { id: draft.id, scheduledFor: when } });
                  return `Scheduled "${draft.title}" in 1 hour.`;
                })
              }
            >
              <Text style={styles.primaryText}>Schedule my draft</Text>
            </Pressable>
          ) : null}
          <Pressable
            accessibilityRole="button"
            style={styles.secondary}
            onPress={() =>
              act("Run due posts", async () => {
                const result = await runDue();
                return result.data?.runDue.message ?? "Ran the pipeline.";
              })
            }
          >
            <Text style={styles.secondaryText}>Run due posts</Text>
          </Pressable>
          <Pressable
            accessibilityRole="button"
            style={styles.secondary}
            onPress={() =>
              act("Mark notifications read", async () => {
                await markRead();
                return `Marked notifications read for ${member.name}.`;
              })
            }
          >
            <Text style={styles.secondaryText}>Mark notifications read</Text>
          </Pressable>
        </View>
        {note ? (
          <Text style={[styles.note, failed ? styles.noteError : styles.noteOk]}>{note}</Text>
        ) : null}
        <Text style={styles.footnote}>
          {workspacePosts} workspace posts · same GraphQL API and shared core as the web tabs. The
          permission check runs on the server here too: a creator pressing “Run due posts” is
          refused.
        </Text>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#f6f5f1" },
  header: { paddingHorizontal: 16, paddingTop: 20, paddingBottom: 12, backgroundColor: "#ffffff" },
  brand: { fontSize: 18, fontWeight: "700", color: "#1d1b18" },
  who: { fontSize: 13, color: "#6b665e", marginTop: 2 },
  plan: { fontSize: 12, color: "#1f5f4a", marginTop: 4 },
  scroll: { flex: 1 },
  scrollInner: { padding: 14, paddingBottom: 24 },
  section: {
    fontSize: 12,
    fontWeight: "700",
    color: "#6b665e",
    textTransform: "uppercase",
    letterSpacing: 0.6,
    marginBottom: 8,
  },
  card: {
    backgroundColor: "#ffffff",
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#e4e0d8",
    padding: 12,
    marginBottom: 8,
  },
  cardHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  title: { fontSize: 14, fontWeight: "600", color: "#1d1b18", flexShrink: 1 },
  status: { fontSize: 11, fontWeight: "700", textTransform: "uppercase", marginLeft: 8 },
  caption: { fontSize: 13, color: "#3b3732", marginTop: 4 },
  meta: { fontSize: 11, color: "#6b665e", marginTop: 6 },
  muted: { fontSize: 13, color: "#6b665e" },
  actions: { marginTop: 12, gap: 8 },
  primary: {
    backgroundColor: "#1d1b18",
    borderRadius: 10,
    paddingVertical: 11,
    paddingHorizontal: 14,
    alignItems: "center",
  },
  primaryText: { color: "#ffffff", fontSize: 13, fontWeight: "600" },
  secondary: {
    borderWidth: 1,
    borderColor: "#cfc9be",
    borderRadius: 10,
    paddingVertical: 10,
    paddingHorizontal: 14,
    alignItems: "center",
    backgroundColor: "#ffffff",
  },
  secondaryText: { color: "#1d1b18", fontSize: 13, fontWeight: "600" },
  note: { fontSize: 12, marginTop: 10, padding: 10, borderRadius: 8 },
  noteOk: { backgroundColor: "#e8f3ee", color: "#1f5f4a" },
  noteError: { backgroundColor: "#fbeae8", color: "#b42318" },
  footnote: { fontSize: 11, color: "#6b665e", marginTop: 14, lineHeight: 16 },
});
