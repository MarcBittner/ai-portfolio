// All people, requests and traffic are invented.
export type SquadId = "activation" | "retention";
export type Kpi = "activation" | "retention";
export type Skill = "React" | "Node services" | "Experiment data" | "On-chain reads";

export interface Engineer { id: string; name: string; level: string; squad: SquadId; growthGoal: Skill; weeksOut: number }
export interface Arm { users: number; converted: number; farmed: number }
export interface Experiment {
  id: string; name: string; kpi: Kpi; hypothesis: string; minLift: number;
  control: Arm; variant: Arm; weeklyPerArm: number; rewardUsd: number; learned: string;
}
export interface Item {
  id: string; title: string; from: "Product" | "Design" | "Research" | "Engineering";
  squad: SquadId; kpi: Kpi; lift: number; confidence: number; weeks: number; skill: Skill; experiment?: string;
}

export const SQUADS: Record<SquadId, string> = { activation: "Activation squad", retention: "Retention squad" };
export const QUARTER_WEEKS = 12;
export const FOCUS = 0.8;
export const BASELINE = { activation: 31.0, retention: 18.0 };
export const TARGET = { activation: 36.0, retention: 22.0 };

export const ENGINEERS: Engineer[] = [
  { id: "priya", name: "Priya", level: "Senior", squad: "activation", growthGoal: "Experiment data", weeksOut: 2 },
  { id: "tomas", name: "Tomas", level: "Mid", squad: "activation", growthGoal: "Node services", weeksOut: 1 },
  { id: "aiko", name: "Aiko", level: "Junior", squad: "activation", growthGoal: "React", weeksOut: 1 },
  { id: "marek", name: "Marek", level: "Senior", squad: "retention", growthGoal: "On-chain reads", weeksOut: 3 },
  { id: "lena", name: "Lena", level: "Mid", squad: "retention", growthGoal: "React", weeksOut: 1 },
  { id: "diego", name: "Diego", level: "Mid", squad: "retention", growthGoal: "Experiment data", weeksOut: 2 },
];

export const EXPERIMENTS: Experiment[] = [
  {
    id: "first-swap", name: "Points for the first swap", kpi: "activation", minLift: 2, rewardUsd: 1.5,
    hypothesis: "New wallets swap sooner when the first swap earns points.",
    control: { users: 9800, converted: 3038, farmed: 118 }, variant: { users: 9800, converted: 3459, farmed: 127 }, weeklyPerArm: 1400,
    learned: "A visible reward at the first swap moves activation. Farming stayed flat.",
  },
  {
    id: "streak", name: "Seven-day streak bonus", kpi: "retention", minLift: 2, rewardUsd: 2,
    hypothesis: "A daily streak brings people back in week 4.",
    control: { users: 10400, converted: 1872, farmed: 104 }, variant: { users: 10400, converted: 2267, farmed: 640 }, weeklyPerArm: 1500,
    learned: "Retention rose but much of it was scripted wallets collecting the bonus. Daily-action rewards need a farming check first.",
  },
  {
    id: "season", name: "Season progress bar", kpi: "retention", minLift: 2, rewardUsd: 0.5,
    hypothesis: "Showing how close the next tier is keeps people active.",
    control: { users: 2000, converted: 360, farmed: 20 }, variant: { users: 2000, converted: 412, farmed: 22 }, weeklyPerArm: 1500,
    learned: "Progress toward a tier is a cheap retention lever.",
  },
  {
    id: "referral", name: "Referral bonus on the home screen", kpi: "activation", minLift: 2, rewardUsd: 3,
    hypothesis: "Invited wallets activate more often.",
    control: { users: 9000, converted: 2790, farmed: 108 }, variant: { users: 9000, converted: 2817, farmed: 135 }, weeklyPerArm: 1200,
    learned: "No activation effect at this placement. Ask research why people skip it before trying again.",
  },
];

export const ITEMS: Item[] = [
  { id: "swap-points", title: "Roll out first-swap points", from: "Product", squad: "activation", kpi: "activation", lift: 3.5, confidence: 0.6, weeks: 6, skill: "Node services", experiment: "first-swap" },
  { id: "checklist", title: "Onboarding checklist with rewards", from: "Design", squad: "activation", kpi: "activation", lift: 2.0, confidence: 0.6, weeks: 8, skill: "React" },
  { id: "fees", title: "Explain network fees before the first swap", from: "Research", squad: "activation", kpi: "activation", lift: 1.5, confidence: 0.7, weeks: 5, skill: "React" },
  { id: "referral-v2", title: "Referral bonus everywhere", from: "Product", squad: "activation", kpi: "activation", lift: 2.5, confidence: 0.5, weeks: 7, skill: "Node services", experiment: "referral" },
  { id: "events", title: "Typed analytics events for the funnel", from: "Engineering", squad: "activation", kpi: "activation", lift: 0.5, confidence: 0.9, weeks: 4, skill: "Experiment data" },
  { id: "farm-guard", title: "Farming check on reward claims", from: "Engineering", squad: "retention", kpi: "retention", lift: 1.0, confidence: 0.8, weeks: 7, skill: "On-chain reads" },
  { id: "streak-v2", title: "Streak bonus for everyone", from: "Product", squad: "retention", kpi: "retention", lift: 3.0, confidence: 0.5, weeks: 5, skill: "Node services", experiment: "streak" },
  { id: "progress", title: "Tier progress on the home screen", from: "Design", squad: "retention", kpi: "retention", lift: 2.5, confidence: 0.5, weeks: 7, skill: "React", experiment: "season" },
  { id: "rewards-center", title: "Rewards center redesign", from: "Design", squad: "retention", kpi: "retention", lift: 1.5, confidence: 0.5, weeks: 14, skill: "React" },
  { id: "digest", title: "Weekly points digest message", from: "Research", squad: "retention", kpi: "retention", lift: 1.0, confidence: 0.6, weeks: 6, skill: "Experiment data" },
];
