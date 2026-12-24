export type Route = "hands" | "desk" | "ship";
export type Office = { office: string; lat: number; lon: number; people: number };
export type Seat = { seat: string; home: string; hours: number };
export type Rules = Record<
  | "stopped_days" | "routine_days" | "partner_days" | "max_drive" | "load" | "walkups_to_desk" | "desk_spare" | "seat_cost"
  | "mile_cost" | "callout" | "partner_hour" | "lost_day" | "desk_hour" | "ship_cost" | "min_saving" | "growth" | "gap_weeks",
  number
>;
export type Scenario = {
  offices: Office[];
  team: Seat[];
  leaver: string | null;
  tickets_csv: string | null;
  playbook: Record<string, Route>;
  rules: Rules;
};
export type Cover = { office: string; how: "resident" | "drive" | "partner" | "none"; from: string | null; drive: number; why: string };
export type Hub = { city: string; seats: number; used: number; cap: number; hours: number; own: number };
export type Option = {
  city: string | null;
  seats: number;
  yearly: number;
  cost: Record<"seats" | "mileage" | "partner" | "lost" | "desk" | "ship", number>;
  weekly: number;
  desk: number;
  fails: string[];
  late_quarter: number;
  hubs: Hub[];
  offices: Cover[];
};
export type Need = {
  office: string;
  people: number;
  onsite: number;
  hands: number;
  stopped: number;
  visits: number;
  walkups: number;
  walkup_tickets: number;
  categories: Record<string, { tickets: number; hours: number; route: Route }>;
};
export type Advice = {
  kind: "refill" | "move" | "close" | "add" | "none";
  city: string | null;
  reference: string | null;
  title: string;
  passes: boolean;
  saving: number;
  reasons: string[];
  equal: string[];
  blocked: { city: string | null; saving: number; why: string } | null;
  todo: string[];
};
export type Rejected = { line: number; reason: string };
export type Plan = {
  advice: Advice;
  options: Option[];
  note: string;
  needs: Need[];
  log: {
    tickets: number; rejected: Rejected[]; rejected_count: number; remote: number; filled: number; unknown: string[];
    weeks: number; first: string; last: string;
  };
};
export type Stress = {
  contenders: (string | null)[];
  score: number[];
  cases: { case: string; title: string; results: { holds: boolean; fails: boolean; gap: number | null }[] }[];
};
export type Imported = {
  offices: Office[]; team: Seat[]; tickets: number; remote: number; filled: number; unknown: string[]; weeks: number;
  rejected: Rejected[]; rejected_count: number;
};
