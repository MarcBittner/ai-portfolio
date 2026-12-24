export type Level = "holds" | "spends" | "breaks";
export type Files = Record<string, string>;

export interface Service {
  name: string;
  cls: string;
  status: Level;
  paused: boolean;
  unit: string;
  bad: number;
  left: number;
  allowed: number;
  slo: number | null;
  first: string | null;
  turned_away: number;
  reasons: { cause: string; minutes: number; text: string }[];
  timeline: { needed: number[]; ready: number[]; short: boolean[] };
}

export interface Scenario {
  verdict: { level: Level; title: string; points: string[] };
  services: Service[];
  cost: number;
  cost_per_game: number;
  peak_nodes: number;
  holds_to: number;
}

export interface Check {
  days: string[];
  freeze: string;
  start: number;
  time_zone: string;
  waves: { at: number; time: string; label: string; games: number }[];
  current: Scenario;
  double: Scenario;
}

export interface Change {
  id: string;
  kind: string;
  title: string;
  why: string;
  owner: string;
  start_by: string;
  today: boolean;
  skipped: string;
}

export interface Plan {
  scenario: Scenario;
  changes: Change[];
  closed: { id: string; title: string; text: string }[];
  files: Files;
  diff: string;
  brief: string;
}
