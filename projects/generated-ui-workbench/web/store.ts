import { create } from "zustand";
import { audit } from "./core/audit";
import { applyOp, type Op } from "./core/ops";
import { plan } from "./core/planner";
import { emptyPage, type UiNode } from "./core/schema";

export interface Step {
  ask: string;
  note: string;
  result: "applied" | "blocked" | "skipped";
  reason?: string;
}

interface State {
  page: UiNode;
  past: UiNode[];
  steps: Step[];
  published: boolean;
  run: (prompt: string) => void;
  fix: (op: Op) => void;
  undo: () => void;
  publish: () => void;
  reset: () => void;
}

export const useWorkbench = create<State>((set, get) => ({
  page: emptyPage(),
  past: [],
  steps: [],
  published: false,
  run(prompt) {
    const { page } = get();
    let next = page;
    const steps: Step[] = [];
    for (const p of plan(prompt, page)) {
      if (!p.op) {
        steps.push({ ask: p.ask, note: p.note, result: "skipped" });
        continue;
      }
      const r = applyOp(next, p.op);
      if (r.blocked) steps.push({ ask: p.ask, note: p.note, result: "blocked", reason: r.blocked.message });
      else {
        next = r.page;
        steps.push({ ask: p.ask, note: p.note, result: "applied" });
      }
    }
    set((s) => ({
      page: next,
      past: next === page ? s.past : [...s.past, page],
      steps: [...steps, ...s.steps].slice(0, 30),
      published: false,
    }));
  },
  fix(op) {
    const r = applyOp(get().page, op);
    if (!r.blocked) set((s) => ({ page: r.page, past: [...s.past, s.page], published: false }));
  },
  undo() {
    set((s) => (s.past.length ? { page: s.past[s.past.length - 1]!, past: s.past.slice(0, -1), published: false } : s));
  },
  publish() {
    if (audit(get().page).length === 0) set({ published: true });
  },
  reset: () => set({ page: emptyPage(), past: [], steps: [], published: false }),
}));
