import { bestPlan, usualPlan, useful, depth } from "./plan";
import type { Change, Fix, Policy, Repo } from "./types";

export type Job = { repo: Repo; changes: Change[]; fixes: Fix[]; policy: Policy; budget: number };

self.onmessage = (e: MessageEvent<Job>) => {
  const { repo, changes, fixes, policy, budget } = e.data;
  self.postMessage({
    best: bestPlan(repo, changes, fixes, policy, budget), usual: usualPlan(repo, changes, fixes, policy, budget),
    tried: Math.min(depth(repo), useful(repo, changes, fixes, policy).length),
  });
};
