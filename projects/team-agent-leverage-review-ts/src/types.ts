export type Verdict = "SAVES" | "REWORK_OFFSET" | "NO_CHANGE" | "TOO_LITTLE";

export interface Pr {
  id: string;
  uid: string;
  week: number;
  title: string;
  assisted: boolean;
  lines: number;
  cycle_h: number;
  review_rounds: number;
  tests_added: boolean;
  fix_h: number;
}

export interface Person {
  uid: string;
  name: string;
  claimed_pct: number;
  start_week: number;
}

export interface Team {
  people: Person[];
  prs: Pr[];
}

export interface Measure {
  uid: string;
  n: number;
  n_assisted: number;
  n_plain: number;
  claimed_pct: number;
  verdict: Verdict;
  reason: string;
  median_assisted_h?: number;
  median_plain_h?: number;
  raw_saving_pct?: number;
  adjusted_saving_pct?: number;
  adjusted_ci_pct?: [number, number];
  fix_rate_assisted_pct?: number;
  fix_rate_plain_pct?: number;
  tests_assisted_pct?: number;
  tests_plain_pct?: number;
  tests_dropping?: boolean;
  claim_gap_pct?: number;
  claim_holds?: boolean;
}

export interface Brief {
  strength: string;
  growth: string;
  ask: string;
  cites: string[];
}
