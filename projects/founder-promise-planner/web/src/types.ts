export type Kind = "proper" | "quick" | "hand";

export interface Way {
  id: string;
  kind: Kind;
  label: string;
  days: number;
  /** Hand work this way costs, in days a week for each customer who uses it. */
  load: number;
  /** Days to replace it with the proper way: a fixed part and a part for each customer. */
  undo: number;
  undoPer: number;
  /** Set when no later work can repair the choice. Holds the reason. */
  oneWay?: string;
}

export interface Piece {
  id: string;
  name: string;
  words: string[];
  after: string[];
  ways: Way[];
  /** A way the reader has fixed, or one that is already under way. */
  pinned?: string;
  done?: string;
  /** Payback days already worked. */
  paid?: number;
}

export interface Need {
  piece: string;
  /** The customer accepts only the proper way. */
  strict?: boolean;
  /** Later date for this part alone. */
  by?: string;
}

export interface Pledge {
  id: string;
  customer: string;
  date: string;
  worth: number;
  signed: boolean;
  needs: Need[];
}

export interface Plan {
  from: string;
  until: string;
  buildDays: number;
  support: number;
  pieces: Piece[];
  promises: Pledge[];
}
