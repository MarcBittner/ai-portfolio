import { bestPlan, depth, effects, useful, usualPlan } from "./plan";
import type { Change, Fix, Policy, Repo } from "./types";

type Base = { repo: Repo; changes: Change[]; fixes: Fix[]; policy: Policy };
/** The search for the best plan, or the effect of each refactor on a selection. */
export type Job = (Base & { all: Fix[]; budget: number }) | (Base & { chosen: string[] });

self.onmessage = ({ data }: MessageEvent<Job>) => {
  const { repo, changes, fixes, policy } = data;
  if ("chosen" in data) return self.postMessage(effects(repo, changes, fixes, policy, data.chosen));
  const n = useful(repo, changes, fixes, policy).length;
  self.postMessage({
    best: bestPlan(repo, changes, fixes, policy, data.budget), usual: usualPlan(repo, changes, data.all, policy, data.budget),
    tried: Math.min(depth(repo), n), useful: n,
  });
};
