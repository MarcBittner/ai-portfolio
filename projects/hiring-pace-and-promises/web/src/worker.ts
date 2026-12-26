import type { Plan } from "./engine/model";
import { planTeam, type TeamPlan } from "./engine/planner";

export interface Job {
  plan: Plan;
  team: string;
  holdDates: boolean;
}

self.onmessage = (e: MessageEvent<Job>) => {
  const { plan, team, holdDates } = e.data;
  const found: TeamPlan = planTeam(plan, team, holdDates);
  self.postMessage(found);
};
