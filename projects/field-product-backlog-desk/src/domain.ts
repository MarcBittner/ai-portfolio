export const ROLES = ["end_user", "mission_owner", "buyer", "authorizing_official"] as const;
export type Role = (typeof ROLES)[number];

export const ROLE_LABEL: Record<Role, string> = {
  end_user: "End user",
  mission_owner: "Mission owner",
  buyer: "Buyer",
  authorizing_official: "Authorizing official",
};

export const STAGES = ["concept", "spec", "prototype", "build", "demo", "production", "iteration"] as const;
export type Stage = (typeof STAGES)[number];

export interface Step {
  id: string;
  name: string;
  minutesPerShift: number;
}

export interface Observation {
  id: string;
  stepId: string;
  speaker: string;
  text: string;
  role: Role;
}

export interface Commitment {
  label: string;
  week: number;
}

export interface Evidence {
  acceptance?: string;
  userTrial?: string;
  offlineEval?: string;
  authorization?: string;
  fieldFeedback?: string;
}

export interface Item {
  id: string;
  title: string;
  points: number;
  stage: Stage;
  observationIds: string[];
  dependsOn: string[];
  commitment?: Commitment;
  evidence: Evidence;
}

export interface Board {
  product: string;
  pointsPerWeek: number;
  steps: Step[];
  observations: Observation[];
  items: Item[];
}
