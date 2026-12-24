export type Rsvp = "yes" | "no" | "pending";

export interface Party {
  name: string;
  rsvp: Rsvp;
  seats: number;
  meal: string;
}

export interface ChangeEvent {
  id: string;
  wedding: string;
  party: string;
  op: "set" | "delete";
  updateTime: string;
  before: Party | null;
  after: Party | null;
  /** True when no queue event exists and the change was found by reading Firebase. */
  direct: boolean;
}

export interface FirebaseParty {
  id: string;
  updateTime: string;
  party: Party;
}

export interface Phone {
  owner: string;
  app: string;
  lastSeen: string;
}

export interface WeddingInput {
  id: string;
  couple: string;
  date: string;
  parties: FirebaseParty[];
  phones: Phone[];
}

/** What a manager exports: Firebase documents, and queue events in the order they arrived. */
export interface Dataset {
  asOf: string;
  weddings: WeddingInput[];
  events: ChangeEvent[];
}

export interface Difference {
  party: string;
  firebase: Party | null;
  postgres: Party | null;
}

export interface Outcome {
  headcount: number;
  differences: Difference[];
}

export interface TapeEntry extends ChangeEvent {
  /** Place in the queue, counted from 1 inside the wedding. */
  arrival: number;
}

export interface SplitParty {
  party: string;
  base: Party | null;
  phone: Party | null;
  website: Party | null;
  conflict: boolean;
}

export interface WeddingEvidence {
  id: string;
  couple: string;
  date: string;
  partyCount: number;
  headcount: number;
  phones: Phone[];
  store: "firebase" | "postgres";
  /** Outcome index for each of the 32 fix combinations. */
  byMask: number[];
  outcomes: Outcome[];
  tape: TapeEntry[];
  /** Only for a moved wedding whose two stores no longer agree. */
  split: SplitParty[];
}

export interface Evidence {
  asOf: string;
  shipped: number;
  weddings: WeddingEvidence[];
}

export interface Engineer {
  name: string;
  freeDays: number;
  knows: Area[];
  busyOn: FixId | null;
}

export type Area = "Sync worker" | "Guest API" | "Firebase";
export type FixId = "compare" | "marker" | "ledger" | "count" | "trigger";

export interface Settings {
  freezeDays: number;
  phoneWindow: number;
  pair: boolean;
  fixDays: Record<FixId, number>;
}
