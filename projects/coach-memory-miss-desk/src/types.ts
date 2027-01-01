export type Kind = "goal" | "promise" | "fact" | "health" | "limit";
export type Step = "write" | "update" | "find" | "fit";

export interface Policy {
  /** Write: which kinds of line become a note. Each level adds to the one before. */
  write: "goals" | "facts" | "limits";
  /** Update: what happens to an older note when a newer one on the same subject arrives. */
  update: "keep" | "changed" | "newest";
  /** Find: days until a note counts half. 0 means notes do not fade. */
  fadeDays: number;
  /** Find: how many notes may be picked for one reply. */
  notes: number;
  /** Fit: prompt tokens reserved for notes. */
  room: number;
  /** Fit: health notes always go in, before the others. */
  healthFirst: boolean;
}

export interface Label {
  lineId: string;
  want: "need" | "ban";
  /** For a ban: the line in which the member changed it or asked not to hear it. */
  because?: string;
}

export interface Case {
  id: string;
  title: string;
  member: string;
  asked: string;
  message: string;
  serious: boolean;
  labels: Label[];
  own: boolean;
}

/** One line the member said before the message, as the recall query returns it. */
export interface Row {
  caseId: string;
  lineId: string;
  text: string;
  saidOn: string;
  seq: number;
  kind: Kind | null;
  topic: string | null;
  changes: boolean;
  kept: boolean;
  closedBy: string | null;
  limitedBy: string | null;
  matched: string[];
  words: number;
  sameTopic: boolean;
  score: number;
  tokens: number;
}

export type Fate = "nothing" | "unwritten" | "closed" | "limited" | "unranked" | "cut" | "in";
export interface Placed extends Row {
  fate: Fate;
  rank: number | null;
}

export interface Fault {
  step: Step;
  lineId: string;
  why: string;
}
export interface Finding extends Label {
  ok: boolean;
  faults: Fault[];
}
