// What a visitor changed on the desk. It lives in this browser tab only.
import samples from "./samples.json";
import { BRIEF, judge, type Ask, type Brief, type Measured, type Photo, type PhotoSet, type Verdict } from "./rules";

export interface Reply extends Photo { answers: string }
export type Sample = PhotoSet & { replies: Reply[] };
export const SAMPLES = samples as unknown as Sample[];

export interface Edit { out: number[]; typed: Record<number, string>; added: Photo[] }
export interface Decision { kind: "paid" | "returned" | "closed"; key: string }
export interface Desk { brief: Brief; edits: Record<string, Edit>; decided: Record<string, Decision> }
export const fresh = (): Desk => ({ brief: { ...BRIEF }, edits: {}, decided: {} });
export const noEdit: Edit = { out: [], typed: {}, added: [] };

export function current(s: Sample, e: Edit = noEdit, measured: Record<string, Measured> = {}): PhotoSet {
  const photos = [...s.photos, ...e.added].map((p) => ({
    ...p, m: measured[p.url!] ?? p.m, out: e.out.includes(p.no), typed: e.typed[p.no] ?? p.typed,
  }));
  return { id: s.id, birth: s.birth, sent: s.sent, lang: s.lang, photos };
}

/** The sample answers that fit what is asked right now. */
export const repliesFor = (s: Sample, asks: Ask[], e: Edit = noEdit): Reply[] =>
  s.replies.filter((r) => !e.added.some((a) => a.url === r.url) && asks.some((a) => r.answers === (a.kind === "original" ? String(a.no) : a.kind)));

export const keyOf = (v: Verdict) => [v.state, v.cents, v.kept.map((k) => k.photo.no + k.role + (k.dir ?? "")).join(), v.asks.map((a) => a.kind + (a.no ?? "")).join()].join("|");
/** A decision holds only for the verdict it was made on. */
export const standing = (d: Decision | undefined, v: Verdict) => (d && d.key === keyOf(v) ? d.kind : null);

export interface Totals { open: number; payPhotos: number; payCents: number; askPhotos: number; askSets: number; close: number }
export function totals(desk: Desk): Totals {
  const t: Totals = { open: 0, payPhotos: 0, payCents: 0, askPhotos: 0, askSets: 0, close: 0 };
  for (const s of SAMPLES) {
    const v = judge(current(s, desk.edits[s.id]), desk.brief);
    if (standing(desk.decided[s.id], v)) continue;
    t.open++;
    if (v.state === "pay") { t.payPhotos += v.kept.length; t.payCents += v.cents; }
    if (v.state === "ask") { t.askPhotos += v.asks.length; t.askSets++; }
    if (v.state === "close") t.close++;
  }
  return t;
}

const KEY = "selfie-set-desk-1";
export function load(): Desk {
  try {
    const d = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (d && d.brief && d.edits && d.decided && Object.keys(BRIEF).every((k) => typeof d.brief[k] === typeof BRIEF[k as keyof Brief])) return d;
  } catch { /* storage is off or holds something else: start with the samples */ }
  return fresh();
}
export function save(d: Desk) {
  try { sessionStorage.setItem(KEY, JSON.stringify(d)); } catch { /* the desk works without it */ }
}
