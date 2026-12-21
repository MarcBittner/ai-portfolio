export type Severity = "block" | "hold";
export type Stage = "tests" | "agent-evals" | "ci" | "hipaa";

export interface Finding {
  rule: string;
  stage: Stage;
  severity: Severity;
  file: string;
  line: number;
  message: string;
  fix: string;
  control: string;
}

export interface ToolGrant {
  name: string;
  scopes: string[];
}

export interface EvalResult {
  name: string;
  before: number;
  after: number;
}

export interface Manifest {
  task: string;
  needs: string[];
  tools: ToolGrant[];
  claim: string;
  ran: { passed: number; failed: number; skipped: number };
  evals: EvalResult[];
}

export interface Change {
  title: string;
  diff: string;
  manifest: Manifest;
}

export interface Verdict {
  verdict: "block" | "hold" | "pass";
  humanReview: boolean;
  findings: Finding[];
  stages: { stage: Stage; status: "pass" | "hold" | "block" }[];
}

export class BadChange extends Error {}
