export type Limits = {
  /** no number in the lesson may be larger */
  max: number;
  belowZero: boolean;
  /** even: every division comes out even. remainder: 4 r 1 is fine. fraction: 4 1/6 is fine too. */
  division: "even" | "remainder" | "fraction";
  denominators: number[] | "to100";
  decimalPlaces: number;
};

export type Block = { id: string; say: string; show: string };
export type Practice = {
  id: string; question: string; choices: string[]; answer: string; calculation: string; hint: string; steps: string[];
};
export type Lesson = {
  id: string;
  child?: number;
  grade: number;
  skill: string;
  theme?: string;
  /** may only make the grade's limits tighter */
  limits?: Partial<Limits>;
  blocks: Block[];
  practice: Practice[];
};

/** words: the line has no number and no sum in it, so there is nothing to work out. */
export type Verdict = "right" | "wrong" | "not_checked" | "words";
export type Kind = "equation" | "chain" | "voice" | "unit" | "choices" | "answer" | "story" | "steps" | "grade" | "theme" | "unreadable";
export type LineCheck = { verdict: Verdict; kind?: Kind; reason?: string };
export type Line = LineCheck & { id: string; label: string; text: string };
export type Report = {
  engine: string;
  verdict: "passed" | "failed" | "needs_person";
  counts: Record<Verdict, number> & { total: number };
  lines: Line[];
};
