export type Settings = {
  start: string;
  reviewMinutes: number;
  gainMinutes: number;
  nextMergeMinutes: number;
  nextReleaseMinutes: number;
  selfHealSeconds: number;
  gitPollSeconds: number;
  allowHold: boolean;
};

export type Case = {
  fix: string;
  argo: string;
  git: string;
  previous: string;
  live: string;
  policy: string;
  settings: Settings;
};

export type Incident = Omit<Case, "settings"> & {
  id: string;
  title: string;
  alert: string;
  story: string;
  settings: Partial<Settings>;
};

export type FixState = "in" | "out" | "unread" | "latent";
export type Stretch = { from: number; to: number; state: string };
export type Verdict = "holds" | "undone" | "never" | "unrecorded" | "left-open" | "refused";

export type Plan = {
  id: string;
  title: string;
  runbook: string;
  verdict: Verdict;
  reliefAt: number | null;
  undone: { at: number; until: number | null; by: string; text: string; latent: boolean } | null;
  gitAt: number | null;
  appOff: number;
  parentOff: number;
  tracks: { fix: Stretch[]; app: Stretch[]; parent?: Stretch[] };
  events: { at: number; who: string; text: string; tone: "info" | "good" | "bad" }[];
  failed: { line: string; reason: string }[];
  record: string;
};

export type Answer = {
  app: string;
  parent: string | null;
  start: string;
  fields: { object: string; path: string; from: unknown; to: unknown }[];
  plans: Plan[];
  recommended: string | null;
  reason: string;
  rewrite: { fix: string; why: string } | null;
  findings: { tone: "info" | "warn" | "bad"; text: string }[];
  violations: string[];
  diff: string;
  layoutKept: boolean;
  hotfixProblem: string | null;
};

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(30_000) } : {
      signal: AbortSignal.timeout(30_000),
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. It may be starting up: try again in a few seconds.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Error(data?.error ?? `The server answered with an error (${res.status}).`);
  return data as T;
}

export const getIncidents = () => call<Incident[]>("/api/incidents");
export const assess = (c: Case) => call<Answer>("/api/assess", c);
export const runOwn = (c: Case, runbook: string) => call<Plan>("/api/run", { ...c, runbook });
