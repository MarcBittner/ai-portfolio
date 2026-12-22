export type RuleId = "workspace" | "raw-ping" | "ten-minute" | "daily-unique";

export interface VisitRule {
  id: RuleId;
  label: string;
  tool: string;
  minDwell: number;
  oncePerDay: boolean;
}

export const RULES: VisitRule[] = [
  { id: "workspace", label: "Shared rule: 5+ minutes, once per device per day", tool: "This workspace", minDwell: 5, oncePerDay: true },
  { id: "raw-ping", label: "Every location ping counts", tool: "Old insights tool", minDwell: 0, oncePerDay: false },
  { id: "ten-minute", label: "10+ minutes, every stay", tool: "Old measurement tool", minDwell: 10, oncePerDay: false },
  { id: "daily-unique", label: "Any stay, once per day", tool: "Old campaign tool", minDwell: 0, oncePerDay: true },
];

export interface PlaceRow {
  id: string;
  name: string;
  brand: "yours" | "competitor";
  area: string;
  visits: number;
  visitors: number;
  medianDwell: number;
}

export interface RuleComparison {
  rule: VisitRule;
  visits: number;
}

export interface AudienceSpec {
  placeIds: string[];
  minVisits: number;
  excludeOwnVisitors: boolean;
}

export interface Audience {
  id: string;
  name: string;
  spec: AudienceSpec;
  devices: number;
}

export interface CampaignInput {
  audienceId: string;
  name: string;
  budget: number;
  holdoutPercent: number;
}

export interface Campaign extends CampaignInput {
  id: string;
}

export interface Measurement {
  campaign: Campaign;
  exposed: { devices: number; visited: number; rate: number };
  holdout: { devices: number; visited: number; rate: number };
  liftPoints: number;
  low: number;
  high: number;
  verdict: "lift" | "no-clear-lift" | "too-small";
  incrementalVisitors: number | null;
  costPerIncrementalVisitor: number | null;
}

export interface Answer {
  question: string;
  understood: boolean;
  plannedBy: "model" | "rules";
  query: AudienceSpec | null;
  devices: number | null;
  explanation: string;
}
