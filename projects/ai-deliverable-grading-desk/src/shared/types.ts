export const CRITERIA = ["accuracy", "quality", "usability"] as const;
export type Criterion = (typeof CRITERIA)[number];
export const VERDICTS = ["use as is", "needs edits", "unusable"] as const;
export type Verdict = (typeof VERDICTS)[number];
export type Severity = "major" | "minor";

export interface Sheet {
  kind: "spreadsheet";
  /** Row 1 is the header. A string starting with "=" is a formula. */
  rows: (string | number)[][];
}
export interface Doc {
  kind: "document";
  blocks: { id: string; heading?: string; text: string }[];
}
export interface Deck {
  kind: "slides";
  slides: { id: string; title: string; bullets: string[] }[];
}
export type Artifact = Sheet | Doc | Deck;

export interface Task {
  id: string;
  title: string;
  tool: string;
  request: string;
  source: { headers: string[]; rows: string[][] };
  requirements: {
    sections?: string[];
    maxWords?: number;
    maxBullets?: number;
    /** Cells that must hold a working formula, with the value the source data gives. */
    cells?: Record<string, number>;
  };
  artifact: Artifact;
}

export interface Finding {
  id: string;
  criterion: Criterion;
  severity: Severity;
  where: string;
  message: string;
}

export interface Note {
  where: string;
  criterion: Criterion;
  severity: Severity;
  comment: string;
  fix: string;
}

export interface Submission {
  taskId: string;
  decisions: Record<string, "confirmed" | "dismissed">;
  dismissReasons: Record<string, string>;
  notes: Note[];
  scores: Record<Criterion, number>;
  reasons: Record<Criterion, string>;
  verdict: Verdict;
}

export interface FeedbackRecord {
  id: number;
  task: string;
  tool: string;
  request: string;
  verdict: Verdict;
  scores: Record<Criterion, { score: number; reason: string }>;
  issues: (Omit<Finding, "id"> & { found_by: "check" | "reviewer"; suggested_fix: string })[];
  dismissed_checks: { where: string; message: string; reason: string }[];
}
