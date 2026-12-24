import { useCallback, useEffect, useRef, useState } from "react";
import type { GatewayCount } from "../control/collector.ts";
import type { AttackResult } from "../control/attacks.ts";
import type { CallerState } from "../control/live.ts";
import type { Answers, KeyAnalysis } from "../evidence.ts";
import type { Grant, Pair } from "../grants.ts";
import type { TraceView } from "../gateway/trace.ts";
import type { Stopped } from "../roles.ts";

export type { AttackResult, GatewayCount, Grant, KeyAnalysis, Pair, TraceView };
export type State = "can do everything" | "watching" | "narrowed" | "went back" | "not used" | "revoked";
export interface KeyLine { name: string; state: State; couldDo: number; did: number; didToday: number; lastUsed: number | null; live: boolean; know: string; advice: KeyAnalysis["advice"]; calls: number; laterRefused: number }
export interface Refused { pair: Pair; path?: string[]; line?: number }
export interface AppEvent { id: number; at: number; key: string | null; kind: string; detail: any }
export interface Overview {
  headline: { keys: number; couldDo: number; busiest: number; broken: string[] };
  stops: Stopped[]; keys: KeyLine[]; seats: { mine: boolean; used: number; of: number; freeInSeconds: number }; counts: GatewayCount[]; events: AppEvent[]; jobChanged: boolean; callers: Record<string, CallerState>; now: number;
  measured: { perSecond: number; calls: number; historyCalls: number; gateways: { gateway: string; p50: number | null; p99: number | null; perSecond: number; calls: number }[]; targets: { name: string; of: number; bad: number; allowed: number }[]; memoryMb: Record<string, number | null> };
}
export interface KeyDetail extends KeyLine {
  analysis: KeyAnalysis; answers: Answers; open: string[]; grants: Grant[]; goesAway: number; could: Record<string, string[]>; keeps: string[]; whyNot: string[]; runsLive: boolean;
  watching: { ms: number; needMs: number; calls: number; needCalls: number; wouldRefuse: number; examples: { at: number; operation: string; document: string; pairs: Pair[] }[] };
}

export class Failed extends Error {}
export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const r = await fetch(path, { method, ...(body === undefined ? {} : { headers: { "content-type": "application/json" }, body: JSON.stringify(body) }) }).catch(() => { throw new Failed("The server does not answer. Try again in a moment."); });
  const answer = await r.json().catch(() => null);
  if (!r.ok) throw new Failed(answer?.error ?? `The server answered ${r.status}.`);
  return answer as T;
}

/** Ask again and again. Keeps the last answer when one request fails. */
export function usePolled<T>(path: string | null, everyMs: number) {
  const [data, setData] = useState<{ path: string; value: T } | null>(null), [error, setError] = useState<string | null>(null);
  const latest = useRef(0);
  const load = useCallback(async () => {
    if (!path) return;
    const mine = ++latest.current;
    try { const value = await call<T>(path); if (mine === latest.current) { setData({ path, value }); setError(null); } } catch (e) { if (mine === latest.current) setError((e as Error).message); }
  }, [path]);
  useEffect(() => {
    let stop = false, t: ReturnType<typeof setTimeout>;
    const go = async () => { if (!document.hidden) await load(); if (!stop) t = setTimeout(go, everyMs); };
    void go();
    return () => { stop = true; clearTimeout(t); };
  }, [load, everyMs]);
  return { data: data && data.path === path ? data.value : null, error, reload: load };
}

export const day = (t: number) => new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const clock = (t: number) => new Date(t).toLocaleTimeString("en-GB");
export const count = (n: number) => n.toLocaleString("en-US");
export const things = (n: number, one: string, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;
export const shown = (g: Grant) => (g.kind === "all" ? ["every resource"] : g.kind === "environment" || g.kind === "prefix" ? g.resources.map((r) => `${r}*`) : g.resources.map((r) => (r === "org" ? "the organisation" : r)));
