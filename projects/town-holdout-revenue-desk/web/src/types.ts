export type Arm = "change" | "holdout";
export type Job = "date" | "steady" | "news";
export type JobOrUnread = Job | "unread";
export type Room = "room" | "full";

export interface Town { town: string; pair: string; arm: Arm; fill: number | null }
export interface Row { id: string; date: string; town: string; business: string; product: string; type: "charge" | "refund" | "dispute"; cents: number }

export interface Change {
  id: string; name: string; product: string; billing: "monthly" | "per event";
  /** The special price a change-town buyer sees. A charge at this price in a holdout town means the offer leaked. */
  offerPrice: number | null;
  firstMonth: string;
  /** What the change costs to run, in dollars per town per month. */
  runCost: number;
  /** What the team that built it wants. */
  ask: "ship" | "drop";
}

export interface Dataset { change: Change; towns: Town[]; rows: Row[]; answers: Record<string, string> }

export interface Rules {
  /** Two-sided confidence for the whole test, in percent. */
  confidence: number;
  networkTowns: number;
  /** Smallest yearly win worth shipping, in dollars. */
  minWin: number;
  /** A newsletter counts as full from this share of paid slots, in percent. */
  fullAt: number;
  /** The split by job stays shut while more than this share of the money is unread, in percent. */
  unreadMax: number;
  cardPercent: number; cardFixed: number; disputeFee: number;
}

export interface Scope { towns: "all" | Room; jobs: JobOrUnread[] | "all" }

export interface Estimate {
  pairs: number; mean: number; lo: number; hi: number;
  /** Standard deviation of the pair differences, dollars per town per year. */
  sd: number; perTown: number;
  state: "win" | "loss" | "open" | "thin";
}
