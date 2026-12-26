import type { Capability, Commit, Run, Workspace } from "./types";

export const YOU = "you";
export const isAgent = (by: string) => /^agent|\[bot\]/i.test(by);

export interface Step { w: Workspace; what: string }
/** Typing a number sends one edit a key; Undo takes them back as one. */
export const remember = (past: Step[], step: Step, typed: boolean): Step[] =>
  typed && past[past.length - 1]?.what === step.what ? past : [...past.slice(-29), step];

export const change = (w: Workspace, id: string, f: (c: Capability) => Capability): Workspace =>
  ({ ...w, capabilities: w.capabilities.map((c) => (c.id === id ? f(c) : c)) });

/** An id that neither the list nor the waiting changes use yet. */
export function freeId(start: string, taken: string[]): string {
  if (!taken.includes(start)) return start;
  let n = 2;
  while (taken.includes(`${start}-${n}`)) n++;
  return `${start}-${n}`;
}

export const mergeWaiting = (c: Capability, id: string): Capability => {
  const m = c.waiting.find((x) => x.id === id);
  return m ? { ...c, commits: [...c.commits, m], waiting: c.waiting.filter((x) => x.id !== id) } : c;
};

const commitIds = (c: Capability) => [...c.commits, ...c.waiting].map((x) => x.id);

/** The fix lands as a commit that names what it fixes, so the old failure waits for a new run. */
export function mergeFix(c: Capability, id: string, today: string): Capability {
  const f = c.fixes.find((x) => x.id === id);
  if (!f) return c;
  const commit: Commit = {
    id: freeId(`fix-${f.id}`.slice(0, 30), commitIds(c)), on: today, by: YOU, files: f.touches,
    summary: `${f.name.slice(0, 180)} (${f.criteria.map((k) => `fixes ${k}`).join(", ")})`.slice(0, 300),
  };
  return { ...c, commits: [...c.commits, commit], fixes: c.fixes.filter((x) => x.id !== id) };
}

export const addRun = (c: Capability, run: Omit<Run, "id">): Capability =>
  ({ ...c, runs: [...c.runs, { ...run, id: freeId(`R${c.runs.length + 1}`, c.runs.map((r) => r.id)) }] });

export function recordCheck(c: Capability, id: string, pass: boolean, today: string): Capability {
  const q = c.checks.find((x) => x.id === id);
  if (!q) return c;
  const read = (r: Run) => r.pass && isAgent(r.testBy) && (!r.reviewedBy || isAgent(r.reviewedBy)) && r.criteria.some((k) => q.criteria.includes(k)) && r.platforms.some((p) => q.platforms.includes(p));
  if (q.kind === "review" && pass) {
    return { ...c, runs: c.runs.map((r) => (read(r) ? { ...r, reviewedBy: YOU } : r)) };
  }
  if (q.kind === "review") {
    // A test that a person rejects proves nothing, so its passes go.
    return { ...c, runs: c.runs.filter((r) => !read(r)) };
  }
  return addRun(c, {
    name: q.name, criteria: q.criteria, platforms: q.platforms, sessions: q.sessions, commit: c.commits[c.commits.length - 1].id,
    on: today, pass, result: "", testBy: YOU,
  });
}

export const setMust = (c: Capability, id: string, rule: string): Capability =>
  ({
    ...c, criteria: c.criteria.map((k) => (k.id !== id ? k : rule === "must" ? { ...k, must: true, choice: null } : { ...k, must: false, choice: rule === "carry" ? "carry" : null })),
  });

export const ruleOf = (k: { must: boolean; choice?: string | null }) => (k.must || k.choice === "prove" ? "must" : k.choice === "carry" ? "carry" : "cheaper");

export const planFix = (c: Capability, criterion: string, hours: number, files: string[]): Capability =>
  ({ ...c, fixes: [...c.fixes, { id: freeId(`fix-${criterion}`, c.fixes.map((f) => f.id)), name: `Fix for ${criterion}`, criteria: [criterion], hours, touches: files }] });
