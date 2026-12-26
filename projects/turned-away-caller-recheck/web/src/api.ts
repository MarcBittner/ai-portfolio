import { useEffect, useState } from "react";
import type { Decision, Pointer } from "./store";

export type Verdict = "callback" | "ask" | "lawyer" | "declined";
export type Ask = { field: string; question: string; options: Record<string, string> | null };
export type Branch = {
  from: string | null; to: string | null; given: string[]; outcome: "callback" | "lawyer" | "declined"; code: string;
  text: string; cite: string; deadline: string | null; deadline_to: string | null; days_left: number | null;
};
export type Result = {
  id: string; verdict: Verdict; why: string; due: string | null; due_now: boolean; days_left: number | null; ask: Ask | null;
  branches: Branch[]; also_ask: string[]; answers: Record<string, string>;
};
export type Line = { n: number; agent: boolean; text: string };
export type Checked = {
  result: Result; facts: { field: string; name: string; line: number; quote: string; by: string }[];
  refused: { field: string; quote: string; why: string }[]; note: string; sent: string[]; bad_reading: Pointer[]; lines: Line[];
};
export type Row = {
  id: string; verdict: Verdict; why: string; due: string | null; due_now: boolean; days_left: number | null; ask: Ask | null;
  caller: string; reason: string; rep_note: string; decision: Decision | null;
};
export type DeskData = {
  rows: Row[]; counts: Record<"calls" | Verdict, number>;
  plan: { needed: number | null; slots: { id: string; day: string; last_safe: string | null; late: boolean; lost: boolean }[] };
};
export type SampleCall = {
  id: string; called: string; caller: string; phone: string; born: string | null; form_state: string; reason: string;
  rep_note: string; lines: Line[]; label?: Verdict; label_why?: string;
};
export type Notice = { days?: number; months?: number; cite: string; may_be_shorter?: string; suit?: boolean };
export type Rule = {
  name: string; suit_years: number; suit_cite: string; older_rule?: { through: string; years: number; why: string };
  minor: string; minor_cite: string; ticket_years?: number; ticket_cite?: string; ticket_note?: string; public: Record<string, Notice>;
  public_note?: string; fault_bar: number | null; fault_cite: string;
};
export type Setup = {
  sample_day: string; model_connected: boolean; reasons: Record<string, string>; rules: Record<string, Rule>;
  options: Record<string, Record<string, string>>;
  desk: SampleCall[]; past: SampleCall[];
};
export type Tally = {
  calls: number; wrong: number; reviewed: number; found: number; missed: string[]; needless: string[]; random: number;
};
export type ScoreData = {
  ask: Tally; trust: Tally; verdicts: Record<string, Verdict>;
  advice: { go: boolean; text: string; minutes: number; minutes_all: number };
};

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** The server may be asleep. A first request that finds it starting is sent again for about 12 seconds. */
export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  for (let tries = 0; ; tries++) {
    let r: Response | undefined;
    try {
      r = await fetch(path, body === undefined ? { signal } : {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal });
    } catch (e) {
      if (signal?.aborted) throw e;
    }
    if (r?.ok) return r.json();
    if (r && r.status < 500) {
      const said = await r.json().catch(() => null);
      throw new Error(said?.message ?? "The server refused this request.");
    }
    if (tries >= 6) throw new Error("The server does not answer. Check the connection and reload the page.");
    await wait(2000);
  }
}

/** Posts again whenever the body changes and drops answers that come too late. */
export function usePost<T>(path: string, body: unknown | null) {
  const key = JSON.stringify(body);
  const [got, set] = useState<{ data?: T; error?: string; key?: string }>({});
  useEffect(() => {
    if (body === null) return;
    const stop = new AbortController();
    call<T>(path, body, stop.signal).then((data) => set({ data, key }))
      .catch((e) => stop.signal.aborted || set((old) => ({ data: old.data, error: e.message, key })));
    return () => stop.abort();
  }, [path, key]);
  return { data: got.data, error: got.error, busy: got.key !== key };
}
