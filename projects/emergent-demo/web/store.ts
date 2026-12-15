import { create } from "zustand";
import { audit, NO_METRICS, type Metrics } from "./core/audit";
import { applyOp, type Op } from "./core/ops";
import { plan } from "./core/planner";
import { emptyPage, type UiNode } from "./core/schema";
import { findFirst, update } from "./core/tree";

export type StepKind = "plan" | "insert" | "set" | "rejected" | "skipped" | "fix" | "rollback" | "publish";

export interface Step {
  id: number;
  kind: StepKind;
  text: string;
  reason?: string;
}

export interface AppVersion {
  v: number;
  note: string;
  tree: UiNode;
}

export const SIGNUP_PROMPT = 'Add a sign-up form with email and password and a button that says "Create account"';

function preload(): UiNode {
  let page = emptyPage();
  for (const p of plan(SIGNUP_PROMPT, page)) page = applyOp(page, p.op!).page;
  return page;
}

function seedVersions(page: UiNode): AppVersion[] {
  const button = findFirst(page, "Button")!;
  const legacy = update(page, button.id, (n) => ({ ...n, props: { ...n.props, tone: "amber" } }));
  return [
    { v: 2, note: "published, current tokens", tree: page },
    { v: 1, note: "published under an older token set", tree: legacy },
  ];
}

let counter = 0;
const stepId = () => (counter += 1);

interface State {
  page: UiNode;
  past: UiNode[];
  steps: Step[];
  versions: AppVersion[];
  streaming: boolean;
  streamDelayMs: number;
  rev: number;
  fresh: string[];
  metrics: Metrics;
  run: (prompt: string) => Promise<void>;
  fix: (op: Op) => void;
  undo: () => void;
  publish: () => void;
  rollback: (v: number) => void;
  setMetrics: (m: Partial<Metrics>) => void;
  reset: () => void;
}

function seed() {
  const page = preload();
  return {
    page,
    past: [] as UiNode[],
    steps: [] as Step[],
    versions: seedVersions(page),
    streaming: false,
    rev: 1,
    fresh: [] as string[],
  };
}

export const isPublishedTree = (page: UiNode, versions: AppVersion[]) => JSON.stringify(versions[0]?.tree) === JSON.stringify(page);

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

export const useWorkbench = create<State>((set, get) => ({
  ...seed(),
  streamDelayMs: 300,
  metrics: NO_METRICS,
  async run(prompt) {
    if (get().streaming) return;
    const before = get().page;
    const planned = plan(prompt, before);
    if (!planned.length) return;
    set((s) => ({ streaming: true, steps: [...s.steps, { id: stepId(), kind: "plan", text: `Plan: ${planned.length} step${planned.length > 1 ? "s" : ""} for "${prompt.slice(0, 60)}"` }] }));
    const rejected = new Set<string>();
    let pushedPast = false;
    for (const p of planned) {
      await sleep(get().streamDelayMs);
      const add = (kind: StepKind, text: string, reason?: string) => set((s) => ({ steps: [...s.steps, { id: stepId(), kind, text, reason }].slice(-80) }));
      if (!p.op) {
        add("skipped", p.note);
        continue;
      }
      if (p.op.kind === "insert" && rejected.has(p.op.parentId)) {
        rejected.add(p.op.node.id);
        add("skipped", `${p.op.node.type} ${p.op.node.id} not inserted: its parent was rejected`);
        continue;
      }
      const r = applyOp(get().page, p.op);
      if (r.blocked) {
        if (p.op.kind === "insert") rejected.add(p.op.node.id);
        add("rejected", `${p.note} -> rejected by the registry`, r.blocked.message);
        continue;
      }
      const target = p.op.kind === "insert" ? p.op.node.id : p.op.id;
      const text = p.op.kind === "insert" ? `insert ${p.op.node.type} ${p.op.node.id} into ${p.op.parentId}` : `set prop ${p.op.id}.${p.op.prop} = ${JSON.stringify(p.op.value)}`;
      set((s) => ({
        page: r.page,
        past: pushedPast ? s.past : [...s.past, before],
        rev: s.rev + 1,
        fresh: [target],
      }));
      pushedPast = true;
      add(p.op.kind === "insert" ? "insert" : "set", text);
    }
    set({ streaming: false });
  },
  fix(op) {
    const r = applyOp(get().page, op);
    if (r.blocked) return;
    const text = op.kind === "set" ? `Apply fix: set ${op.id}.${op.prop} = ${JSON.stringify(op.value)}` : "Apply fix";
    set((s) => ({
      page: r.page,
      past: [...s.past, s.page],
      rev: s.rev + 1,
      fresh: op.kind === "set" ? [op.id] : [],
      steps: [...s.steps, { id: stepId(), kind: "fix" as const, text }].slice(-80),
    }));
  },
  undo() {
    set((s) => (s.past.length ? { page: s.past[s.past.length - 1]!, past: s.past.slice(0, -1), rev: s.rev + 1, fresh: [] } : s));
  },
  publish() {
    const { page, versions, metrics } = get();
    if (audit(page, metrics).length || isPublishedTree(page, versions)) return;
    const v = Math.max(...versions.map((x) => x.v)) + 1;
    set((s) => ({
      versions: [{ v, note: "published through the gate", tree: page }, ...s.versions],
      steps: [...s.steps, { id: stepId(), kind: "publish" as const, text: `Published v${v}: the gate was clean` }].slice(-80),
    }));
  },
  rollback(v) {
    const target = get().versions.find((x) => x.v === v);
    if (!target || JSON.stringify(get().page) === JSON.stringify(target.tree)) return;
    set((s) => ({
      page: target.tree,
      past: [...s.past, s.page],
      rev: s.rev + 1,
      fresh: [],
      steps: [...s.steps, { id: stepId(), kind: "rollback" as const, text: `Rolled back to v${v}: the saved tree is restored as it was` }].slice(-80),
    }));
  },
  setMetrics(m) {
    set((s) => ({ metrics: { ...s.metrics, ...m } }));
  },
  reset: () => set({ ...seed(), metrics: get().metrics }),
}));
