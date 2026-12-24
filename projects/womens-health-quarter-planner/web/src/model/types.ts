export const DESKS = ["science", "clinical", "privacy", "regulatory"] as const;
export type Desk = (typeof DESKS)[number];

export type Beta = { members: number; helped: number; controlMembers: number; controlHelped: number };

export type Launch = {
  id: string;
  name: string;
  team: string;
  must: boolean;
  /** Engineer-weeks left that change health logic or health copy: agents never speed these up. */
  healthWeeks: number;
  /** Engineer-weeks left of ordinary code. */
  ordinaryWeeks: number;
  review: Record<Desk, number>;
  needs: string;
  claim: string;
  narrowClaim: string;
  /** Share of the member benefit that survives the narrower wording, 0 to 100. */
  narrowKeeps: number;
  ruling: "" | "wellness" | "medical";
  outcome: string;
  reach: number;
  plannedLift: number;
  worthLift: number;
  beta: Beta | null;
};

export type Team = {
  id: string;
  engineers: number;
  live: number;
  smallest: number;
  finishedBefore: number;
  finishedWith: number;
  failedBefore: number;
  failedWith: number;
};

export type Quarter = {
  weeks: number;
  overrun: number;
  maxMoves: number;
  hours: Record<Desk, number>;
  teams: Team[];
  launches: Launch[];
};

/** The most engineers one decision can move, in the form and in the search. */
export const MOST_MOVED = 4;

export type Move =
  | { kind: "stop"; launch: string }
  | { kind: "narrow"; launch: string }
  | { kind: "first"; launch: string }
  | { kind: "agents"; team: string }
  | { kind: "people"; from: string; to: string; count: number };
