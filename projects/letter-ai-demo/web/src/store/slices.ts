import { createSlice, type PayloadAction } from "@reduxjs/toolkit";
import type { DraftSentence } from "../types";

export interface LogEntry {
  id: number;
  method: string;
  url: string;
  status: number;
  ms: number;
  kind: "network" | "revalidated" | "error" | "aborted";
  bytes: number;
}

interface LedgerState {
  requests: number;
  revalidated: number;
  cacheHits: number;
  aborted: number;
  streams: number;
  bytesDown: number;
  bytesSaved: number;
  log: LogEntry[];
  lastSync: Record<string, { at: number; kind: "network" | "revalidated" }>;
  seq: number;
}

const ledgerInit: LedgerState = { requests: 0, revalidated: 0, cacheHits: 0, aborted: 0, streams: 0, bytesDown: 0, bytesSaved: 0, log: [], lastSync: {}, seq: 0 };

export const ledger = createSlice({
  name: "ledger",
  initialState: ledgerInit,
  reducers: {
    requestDone(s, a: PayloadAction<{ method: string; url: string; status: number; ms: number; kind: LogEntry["kind"]; bytes: number; saved: number }>) {
      const p = a.payload;
      s.requests += 1;
      if (p.kind === "revalidated") s.revalidated += 1;
      if (p.kind === "aborted") s.aborted += 1;
      s.bytesDown += p.kind === "revalidated" ? 0 : p.bytes;
      s.bytesSaved += p.saved;
      s.seq += 1;
      s.log.unshift({ id: s.seq, method: p.method, url: p.url, status: p.status, ms: p.ms, kind: p.kind, bytes: p.bytes });
      s.log = s.log.slice(0, 14);
      if (p.method === "GET" && (p.kind === "network" || p.kind === "revalidated")) s.lastSync[p.url] = { at: Date.now(), kind: p.kind };
    },
    cacheHit(s) {
      s.cacheHits += 1;
    },
    streamDone(s) {
      s.streams += 1;
    },
  },
});

export interface BriefLine {
  kind: string;
  cites: string[];
  text: string;
}

interface BriefState {
  dealId: string | null;
  status: "idle" | "streaming" | "done" | "error";
  lines: BriefLine[];
  removed: { text: string; reason: string }[];
  error: string | null;
  guardrailDemo: boolean;
}

export const brief = createSlice({
  name: "brief",
  initialState: { dealId: null, status: "idle", lines: [], removed: [], error: null, guardrailDemo: false } as BriefState,
  reducers: {
    started(_s, a: PayloadAction<{ dealId: string; guardrailDemo: boolean }>) {
      return { dealId: a.payload.dealId, status: "streaming", lines: [], removed: [], error: null, guardrailDemo: a.payload.guardrailDemo };
    },
    lineStarted(s, a: PayloadAction<{ kind: string; cites: string[] }>) {
      s.lines.push({ ...a.payload, text: "" });
    },
    appended(s, a: PayloadAction<string>) {
      const l = s.lines[s.lines.length - 1];
      if (l) l.text += a.payload;
    },
    finished(s, a: PayloadAction<{ removed: { text: string; reason: string }[] }>) {
      s.status = "done";
      s.removed = a.payload.removed;
    },
    stopped(s) {
      s.status = s.lines.length ? "done" : "idle";
    },
    failed(s, a: PayloadAction<string>) {
      s.status = "error";
      s.error = a.payload;
    },
    cleared() {
      return { dealId: null, status: "idle", lines: [], removed: [], error: null, guardrailDemo: false } as BriefState;
    },
  },
});

interface DraftState {
  status: "idle" | "streaming" | "done" | "error";
  assetId: string | null;
  dealId: string | null;
  live: { kind: string; text: string }[];
  final: DraftSentence[] | null;
  error: string | null;
}

const draftInit: DraftState = { status: "idle", assetId: null, dealId: null, live: [], final: null, error: null };

export const draft = createSlice({
  name: "draft",
  initialState: draftInit,
  reducers: {
    started(_s, a: PayloadAction<{ assetId: string; dealId: string }>) {
      return { ...draftInit, status: "streaming", assetId: a.payload.assetId, dealId: a.payload.dealId };
    },
    sentenceStarted(s, a: PayloadAction<string>) {
      s.live.push({ kind: a.payload, text: "" });
    },
    appended(s, a: PayloadAction<string>) {
      const l = s.live[s.live.length - 1];
      if (l) l.text += a.payload;
    },
    finished(s, a: PayloadAction<DraftSentence[]>) {
      s.status = "done";
      s.final = a.payload;
    },
    removeUnsupported(s) {
      if (s.final) s.final = s.final.filter((x) => x.status === "ok");
    },
    stopped(s) {
      s.status = s.live.length ? "done" : "idle";
    },
    failed(s, a: PayloadAction<string>) {
      s.status = "error";
      s.error = a.payload;
    },
    cleared() {
      return draftInit;
    },
  },
});

interface PracticeLive {
  personaId: string;
  seller: string;
  buyer: string;
  status: "streaming" | "error";
  error: string | null;
}

export const practiceLive = createSlice({
  name: "practiceLive",
  initialState: null as PracticeLive | null,
  reducers: {
    sent(_s, a: PayloadAction<{ personaId: string; seller: string }>) {
      return { personaId: a.payload.personaId, seller: a.payload.seller, buyer: "", status: "streaming", error: null };
    },
    appended(s, a: PayloadAction<string>) {
      if (s) s.buyer += a.payload;
    },
    failed(s, a: PayloadAction<string>) {
      if (s) {
        s.status = "error";
        s.error = a.payload;
      }
    },
    cleared() {
      return null;
    },
  },
});

export interface Toast {
  id: number;
  severity: "info" | "success" | "warning" | "error";
  message: string;
}

interface UiState {
  mode: "light" | "dark";
  toasts: Toast[];
  walkOpen: boolean;
  seq: number;
  announce: string;
  rows: { rendered: number; total: number } | null;
}

function initialMode(): "light" | "dark" {
  try {
    const saved = localStorage.getItem("revfloor.mode");
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* storage unavailable */
  }
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export const ui = createSlice({
  name: "ui",
  initialState: () => ({ mode: initialMode(), toasts: [], walkOpen: typeof window !== "undefined" && !!window.matchMedia?.("(min-width: 900px)").matches, seq: 0, announce: "", rows: null }) as UiState,
  reducers: {
    toggleMode(s) {
      s.mode = s.mode === "dark" ? "light" : "dark";
    },
    toast(s, a: PayloadAction<{ severity: Toast["severity"]; message: string }>) {
      s.seq += 1;
      s.toasts.push({ id: s.seq, ...a.payload });
    },
    dismissToast(s, a: PayloadAction<number>) {
      s.toasts = s.toasts.filter((t) => t.id !== a.payload);
    },
    setWalkOpen(s, a: PayloadAction<boolean>) {
      s.walkOpen = a.payload;
    },
    setRows(s, a: PayloadAction<{ rendered: number; total: number }>) {
      s.rows = a.payload;
    },
    announce(s, a: PayloadAction<string>) {
      s.announce = a.payload;
    },
    stageRolledBack(s, _a: PayloadAction<{ id: string; message: string }>) {
      void s;
    },
  },
});

export const WALK_STEPS = [
  { id: "deal", title: "Open the at-risk deal", body: "Northgate Freight is 27 of 100. See which calls and contacts pulled the score down.", to: "/deals/D-104" },
  { id: "brief", title: "Prepare the meeting brief", body: "Press Prepare my brief. It streams in, every claim cites a call. Tick the guardrail box to watch invented claims get cut.", to: "/deals/D-104" },
  { id: "rollback", title: "Move a deal that is in legal review", body: "On Meridian Foods press Move to Negotiation. The screen moves at once, the server refuses, and it rolls back.", to: "/deals/D-105" },
  { id: "practice", title: "Practise a call with the CFO", body: "Use the suggested lines, then press End call and score.", to: "/practice/cfo" },
  { id: "draft", title: "Tailor library content to a deal", body: "Open an asset in the library and draft an email for Northgate. Unsupported sentences are flagged.", to: "/library?q=payback" },
  { id: "engineering", title: "Look under the hood", body: "Requests saved by caching, web vitals, bundle sizes and test results.", to: "/engineering" },
] as const;

export type WalkId = (typeof WALK_STEPS)[number]["id"];

export const walk = createSlice({
  name: "walk",
  initialState: { done: {} as Record<string, boolean> },
  reducers: {
    complete(s, a: PayloadAction<WalkId>) {
      s.done[a.payload] = true;
    },
    reset() {
      return { done: {} };
    },
  },
});
