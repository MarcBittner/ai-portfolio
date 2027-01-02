/** All times are whole milliseconds since midnight of the made-up day. Amounts are whole dollars. */
export type Ms = number;

export const START: Ms = 13 * 3_600_000;
export const EXTEND: Ms = 3 * 60_000;
export const CLOCK_MARGIN: Ms = 100;
export const LOOK_EVERY: Ms = 10_000;
export const SWITCH_TAKES: Ms = 20_000;

export type Split = 'bidders' | 'houses';
export type Fault = 'none' | 'late-time' | 'old-end' | 'stale-step';

export interface House {
  id: number;
  address: string;
  opening: number;
  step: number;
  reserve: number;
  plannedEnd: Ms;
}

/** A bid as the generator knows it. `arrived` is the true time and never reaches the log. */
export interface ScriptBid {
  id: number;
  house: number;
  bidder: number;
  amount: number;
  arrived: Ms;
  machine: number;
}

export interface Afternoon {
  houses: House[];
  bids: ScriptBid[];
  /** Clock error of each front door machine, in ms. */
  clocks: number[];
  /** Extra time the front door takes to answer. */
  doorSlow: Ms;
}

/** What the front door writes down. */
export interface DoorEntry {
  id: number;
  house: number;
  bidder: number;
  amount: number;
  stamp: Ms;
  machine: number;
}

export type Reason = 'ok' | 'ended' | 'low';

export interface Answer {
  id: number;
  accepted: boolean;
  reason: Reason;
  version: 1 | 2;
  answeredAt: Ms;
  latency: Ms;
  error: boolean;
}

/** The state one house's sale keeps; both versions read and write it. */
export interface SaleState {
  plannedEnd: Ms;
  opening: number;
  step: number;
  end: Ms;
  highest: number | null;
  leader: number | null;
  leadBid: number | null;
  history: { at: Ms; amount: number }[];
}

export interface BidRequest {
  amount: number;
  /** Time stamped by the front door. */
  door: Ms;
  /** Time a worker picked the bid up. Equals `door` for a service without a queue. */
  worker: Ms;
}

export type Verdict = { accepted: true; end: Ms } | { accepted: false; reason: 'ended' | 'low' };

export type BidService = (bid: BidRequest, sale: SaleState) => Verdict;

export type Wrong = 'refused' | 'taken-late' | 'taken-low' | 'unsure';

export interface Finding {
  bid: number;
  house: number;
  kind: Wrong;
}

/** The "you won" message goes out this long after a sale has ended. Made up, like the other times. */
export const TELL_WINNER_AFTER: Ms = 5 * 60_000;

/** One bid on the small time line of a house. */
export interface Point {
  /** "1:25:04 PM" */
  at: string;
  time: Ms;
  bidder: number;
  amount: number;
  money: string;
  accepted: boolean;
  /** Filled when the answer was wrong or cannot be settled. */
  mark: string | null;
  /** The end after this bid, counting every bid that should count. */
  end: Ms;
  endText: string;
}
