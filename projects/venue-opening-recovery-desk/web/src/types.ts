export type Kind = "rack" | "seats" | "effects" | "projection";
export const KINDS: Kind[] = ["rack", "seats", "effects", "projection"];
export const KIND_NAME: Record<Kind, string> = {
  rack: "Show control rack",
  seats: "Motion seat set",
  effects: "Effects set",
  projection: "Projection set",
};

/** All dates are whole days since 1970-01-01 (UTC). */
export type Day = number;

export interface Venue {
  id: string;
  name: string;
  pilot: boolean;
  film: string;
  target: Day;
  power: string;
  seats: number;
  screen: number;
  needs: Kind[];
  room: Day;
  impact: Day;
  singleLine: Day;
  network: Day;
  manuals: Day;
  missLoss: number;
  dayLoss: number;
  crew: string;
  visit: number;
  shift: boolean;
  /** the leader has promised this date: a plan that misses it is not allowed */
  hold: boolean;
}

export interface Kit {
  id: string;
  kind: Kind;
  power: string;
  size: number;
  venue: string;
  /** factory: date it passes its acceptance test. moving or stock: date it can be on site. */
  state: "factory" | "moving" | "stock";
  date: Day;
  air: boolean;
  /** days already added by approved moves */
  added: number;
}

export interface Crew {
  id: string;
  free: Day;
  /** one-off price of bringing the crew in; 0 for your own crews */
  fee: number;
}

export interface Levers {
  move: boolean;
  air: boolean;
  crews: boolean;
  shift: boolean;
  hire: boolean;
}

export interface Rules {
  stepDays: Record<Kind, number>;
  commissionDays: number;
  shiftSaves: number;
  shiftCost: number;
  seaDays: number;
  airDays: number;
  airCost: Record<Kind, number>;
  moveDays: number;
  moveCost: number;
  travelDays: number;
  rebookCost: number;
  impactLead: number;
  singleLineLead: number;
  networkLead: number;
}

export interface Program {
  today: Day;
  venues: Venue[];
  kits: Kit[];
  crews: Crew[];
  rules: Rules;
  levers: Levers;
  /** most the leader may spend without asking; null means no limit */
  limit: number | null;
  /** money approved in earlier rounds */
  committed: number;
}

export interface Visit {
  venue: string;
  crew: string;
  start: Day;
  open: Day;
  late: number;
  loss: number;
  shift: boolean;
  kits: Partial<Record<Kind, string>>;
}

export type Action =
  | { id: string; type: "move"; kit: string; venue: string; from: string; cost: number }
  | { id: string; type: "air"; kit: string; venue: string; cost: number }
  | { id: string; type: "crew"; crew: string; venue: string; from: string; cost: number }
  | { id: string; type: "shift"; venue: string; cost: number }
  | { id: string; type: "hire"; crew: string; cost: number };

export interface Plan {
  visits: Visit[];
  air: string[];
  actions: Action[];
  spend: number;
  loss: number;
  total: number;
  /** true when the search finished, so no cheaper plan exists under these rules */
  proven: boolean;
}
