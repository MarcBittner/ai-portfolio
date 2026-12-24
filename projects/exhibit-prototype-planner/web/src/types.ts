/** A day is a whole number of days since 1 Jan 1970 (UTC). An "end" day is the morning after the last day of work. */
export type Day = number;

export type Call = "test" | "build" | "both" | "fallback";
export const CALLS: Call[] = ["test", "build", "both", "fallback"];

export interface Route {
  label: string;
  /** Calendar days between placing the order and holding the parts. */
  lead: number;
  /** Working days of hands-on time after the parts arrive. */
  work: number;
  cost: number;
}

export interface PassLine {
  atMost: boolean;
  limit: number;
  unit: string;
  /** Percent of runs that must be inside the limit. */
  share: number;
  runsPerDay: number;
}

export interface Unknown {
  question: string;
  /** Percent chance that the route as drawn works. */
  odds: number;
  fallback: Route;
  /** What losing the idea costs, in money. */
  ideaValue: number;
  skill: string;
  testDays: number;
  testLead: number;
  testCost: number;
  pass: PassLine;
}

export interface Part {
  name: string;
  exhibit: string;
  needs: string[];
  drawn: Route;
  unknown?: Unknown;
  /** Set when a test settled the question. */
  settled?: "works" | "fails";
  notBefore?: Day;
  /** Money already spent on tests. */
  spent?: number;
  /** The reader's own decision, kept over the calculated one. */
  lock?: Call;
  /** Runs recorded so far for a question that is still open. */
  tally?: { inside: number; total: number };
  lastResult?: string;
}

export interface Person {
  name: string;
  skills: string[];
  rate: number;
  from: Day;
  until: Day;
  onProject: boolean;
}

export interface Project {
  name: string;
  today: Day;
  opening: Day;
  slipPerDay: number;
  budget: number;
  holidays: Day[];
  parts: Part[];
  people: Person[];
}
