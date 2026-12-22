import { EvalResult, runEvals } from "./evals";
import { Fleet, Refused } from "./fleet";
import { IMAGES } from "./images";

export const STAGES = [5, 25, 100];
const BAKE_MINUTES = 5;
const PROBES = 4;

export interface Stage {
  percent: number;
  restarts: number;
  healthy: boolean;
}

export interface Rollout {
  image: string;
  evals: EvalResult[];
  stages: Stage[];
  outcome: "promoted" | "rolled back" | "blocked by evals" | "in progress";
}

export function startRollout(fleet: Fleet, version: string): Rollout {
  if (!IMAGES[version]) throw new Refused(`unknown image ${version}`, 400);
  if (fleet.canary) throw new Refused("a rollout is already in progress");
  if (version === fleet.stable) throw new Refused(`${version} is already stable`);
  const evals = runEvals(IMAGES[version]);
  if (!evals.every((e) => e.pass)) {
    fleet.log("rollout", `${version} blocked by evals; no sandbox ran it`);
    return { image: version, evals, stages: [], outcome: "blocked by evals" };
  }
  fleet.canary = { image: version, percent: STAGES[0] };
  fleet.log("rollout", `${version} passed evals, canary at ${STAGES[0]}%`);
  return { image: version, evals, stages: [], outcome: "in progress" };
}

/**
 * Bake one stage, then widen or roll back. Health is judged on canary probes that run the candidate image,
 * so a 5% stage is measured even when the real fleet is too small to receive one.
 */
export function advanceRollout(fleet: Fleet, rollout: Rollout): Rollout {
  if (rollout.outcome !== "in progress" || !fleet.canary) throw new Refused("no rollout in progress");
  const { image, percent } = fleet.canary;
  const spec = IMAGES[image];
  let restarts = 0;
  for (let p = 0; p < PROBES; p++) {
    let mem = 180;
    for (let m = 0; m < BAKE_MINUTES; m++) {
      mem += spec.leakMbPerMin;
      if (mem > spec.memMb) {
        restarts++;
        mem = 180;
      }
    }
  }
  const healthy = restarts === 0;
  rollout.stages.push({ percent, restarts, healthy });
  if (!healthy) {
    fleet.canary = null;
    for (const s of fleet.sandboxes) {
      if (s.image !== image) continue;
      if (s.state === "running") fleet.stop(s.id, "moved off the rolled-back image");
      // Workspace files carry over; image files come from the stable image.
      if (s.snapshot) s.snapshot.image = s.image = fleet.stable;
    }
    rollout.outcome = "rolled back";
    fleet.log("rollout", `${image} rolled back at ${percent}%: ${restarts} canary restarts`);
    return rollout;
  }
  const next = STAGES[STAGES.indexOf(percent) + 1];
  if (next === undefined) {
    fleet.stable = image;
    fleet.canary = null;
    rollout.outcome = "promoted";
    fleet.log("rollout", `${image} is now stable`);
  } else {
    fleet.canary = { image, percent: next };
    fleet.log("rollout", `${image} healthy at ${percent}%, widened to ${next}%`);
  }
  return rollout;
}
