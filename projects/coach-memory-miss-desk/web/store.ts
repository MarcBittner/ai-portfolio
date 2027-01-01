import { computed, reactive, ref } from "vue";
import type { Reply } from "../src/coach.ts";
import type { Replay } from "../src/replay.ts";
import type { Case, Finding, Kind, Placed, Policy, Step } from "../src/types.ts";

export interface CaseHead { id: string; title: string; member: string; asked: string; serious: boolean; own: boolean; right: boolean }
export interface Release { n: number; policy: Policy; note: string; prev: number | null }
export interface State { ws: string; live: number; suite: number; releases: Release[]; model: boolean; cases: CaseHead[] }
export interface Trace { case: Case; ok: boolean; tokens: number; findings: Finding[]; rows: Placed[]; prompt: string; reply: string; ms: number }
export interface ReplayResult extends Replay { policy: Policy; maxGrowth: number; live: number; suite: number }
export interface ReadLine { saidOn: string; speaker: "member" | "coach"; text: string; kind: Kind | null; topic: string | null; changes: boolean }
export interface OwnInput {
  title: string; member: string; asked: string; message: string; serious: boolean; talk: string;
  labels: { line: number; want: "need" | "ban"; because?: number }[];
}

const KEY = "coach-memory-miss-desk";
interface Kept { ws: string; releases: Release[]; own: { id: string; input: OwnInput }[] }
function load(): Kept {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (k && typeof k.ws === "string" && Array.isArray(k.releases) && Array.isArray(k.own)) return k;
  } catch { /* private mode or a damaged entry: start fresh */ }
  return { ws: "", releases: [], own: [] };
}
let kept = load();
function save() {
  try {
    localStorage.setItem(KEY, JSON.stringify(kept));
  } catch { /* the page works without it, only a restart is not survived */ }
}

export class ApiError extends Error {
  readonly status: number;
  readonly more: { gone?: boolean; stale?: boolean };
  constructor(message: string, status: number, more: { gone?: boolean; stale?: boolean } = {}) {
    super(message);
    this.status = status;
    this.more = more;
  }
}
async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { method, headers: { "content-type": "application/json", "x-workspace": kept.ws }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError("The server cannot be reached. Check your connection and try again.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new ApiError(data?.error ?? "The server gave no proper answer. Try again in a moment.", res.status, data ?? {});
  return data as T;
}

export const state = ref<State | null>(null);
function accept(s: State) {
  const own = s.cases.filter((c) => c.own);
  kept = { ws: s.ws, releases: s.releases, own: kept.own.slice(0, own.length).map((k, i) => ({ ...k, id: own[i]!.id })) };
  save();
  state.value = s;
}
export const notice = ref("");

let waking: Promise<void> | null = null;
/** A demo that slept has an empty database. The page hands back what it remembers, and the server checks it like new input. */
function wake(): Promise<void> {
  waking ??= (async () => {
    const had = kept.releases.length > 1 || kept.own.length > 0;
    const body = { releases: kept.releases.toReversed(), cases: kept.own.map((o) => o.input) };
    try {
      accept(await call<State>("POST", "/api/workspace", body));
      if (had) notice.value = "The demo had gone to sleep. Your versions and your own misses were put back.";
    } catch (e) {
      if (!(e instanceof ApiError) || e.status !== 422) throw e;
      kept = { ws: "", releases: [], own: [] };
      accept(await call<State>("POST", "/api/workspace", {}));
      notice.value = "The demo had gone to sleep and your changes could not be put back. This is the sample again.";
    }
  })().finally(() => (waking = null));
  return waking;
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  try {
    return await call<T>(method, path, body);
  } catch (e) {
    if (!(e instanceof ApiError) || !e.more.gone) throw e;
    await wake();
    return call<T>(method, path, body);
  }
}

export async function refresh() {
  if (!kept.ws) await wake();
  else accept(await api<State>("GET", "/api/state"));
}
export async function addOwn(input: OwnInput): Promise<string> {
  const r = await api<{ id: string; state: State }>("POST", "/api/cases", input);
  kept.own.push({ id: r.id, input });
  accept(r.state);
  return r.id;
}
export async function removeOwn(id: string) {
  const s = await api<State>("DELETE", `/api/cases/${id}`);
  kept.own = kept.own.filter((o) => o.id !== id);
  accept(s);
}
export const take = accept;
export function forget() {
  kept.own = [];
  kept.releases = [];
}

export const livePolicy = computed<Policy | null>(() => state.value?.releases.find((r) => r.n === state.value!.live)?.policy ?? null);
export const draft = reactive<{ policy: Policy | null }>({ policy: null });
export const samePolicy = (a: Policy | null, b: Policy | null) =>
  !!a && !!b && (Object.keys(a) as (keyof Policy)[]).every((k) => a[k] === b[k]);

export const STEPS: { id: Step; name: string; does: string }[] = [
  { id: "write", name: "Write", does: "Which lines become notes" },
  { id: "update", name: "Update", does: "What happens to an older note" },
  { id: "find", name: "Find", does: "Which notes are picked for this message" },
  { id: "fit", name: "Fit", does: "What goes into the prompt" },
];
export const WRITE: Record<Policy["write"], string> = { goals: "Goals and promises", facts: "Also facts and health", limits: "Also limits (“don't bring up…”)" };
export const UPDATE: Record<Policy["update"], string> = { keep: "Keep both notes", changed: "Close on a stated change", newest: "Newest note wins" };
export const FADE: Record<number, string> = { 0: "Never fade", 365: "Half weight after 365 days", 180: "Half weight after 180 days", 60: "Half weight after 60 days" };
export const stepName = (s: Step | null) => STEPS.find((x) => x.id === s)?.name ?? "";
export const day = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export type { Reply };
