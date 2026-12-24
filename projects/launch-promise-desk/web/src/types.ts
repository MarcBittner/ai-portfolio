export type Skill = "scoping" | "integration" | "language" | "platform";
export type Channel = "voice" | "chat" | "email";

export interface Person {
  id: string;
  name: string;
  skills: Skill[];
  daysPerWeek: number;
  away: { from: string; to: string }[];
}

export interface Partner {
  id: string;
  name: string;
  skill: Skill;
  ratePerDay: number;
  daysPerWeek: number;
  weeks: number;
  startsInDays: number;
}

export interface Market {
  id: string;
  name: string;
  /** Personal data must be stored inside the country. */
  inCountry: boolean;
}

/** Something a launch needs that the product may not have yet: a language, a connector, a place to host. */
export interface Capability {
  id: string;
  kind: "language" | "system" | "hosting";
  name: string;
  nameRu?: string;
  ready: boolean;
  skill: Skill;
  /** Days for the regional team to build or tune it; null when only the global Product team can. */
  ownDays: number | null;
  /** Date the global Product team has given; null when there is none. */
  productDate: string | null;
  /** Measured test conversations. When present it decides readiness and `ready` is ignored. */
  evidence?: { passed: number; total: number; bar: number };
}

export interface Deal {
  id: string;
  name: string;
  market: string;
  stage: "signed" | "open";
  languages: string[];
  channels: Channel[];
  systems: string[];
  hosting: "rule" | "customer-site";
  askedDate: string;
  value: number;
  chance: number;
  penaltyPerWeek: number;
  toleranceWeeks: number;
  /** Parts the customer would take in a second release, and the discount that would cost. */
  canFollow: { item: string; price: number }[];
  doneSteps: ("scoping" | "security")[];
}

export interface Fire {
  id: string;
  customer: string;
  what: string;
  skill: Skill;
  days: number;
}

export interface Effort {
  scoping: number;
  security: number;
  connect: number;
  acceptance: number;
  pilot: number;
}

export type Move =
  | { kind: "reorder"; order: string[] }
  | { kind: "later"; deal: string; item: string }
  | { kind: "partner"; partner: string }
  | { kind: "decline"; deal: string };

export interface Board {
  version: 1;
  asOf: string;
  overrunPct: number;
  /** Advice may not break a signed date that holds today, whatever it would save. */
  protectSigned: boolean;
  effort: Effort;
  people: Person[];
  partners: Partner[];
  markets: Market[];
  languages: { id: string; name: string }[];
  capabilities: Capability[];
  deals: Deal[];
  fires: Fire[];
  order: string[];
  taken: Move[];
}
