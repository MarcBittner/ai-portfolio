export interface Criterion {
  id: string;
  label: string;
  strict: RegExp;
  weak: RegExp;
  say: string[];
  paraphrase: string[];
}
export interface Outcome {
  id: string;
  name: string;
  course: string;
  criteria: Criterion[];
}
export interface Artifact {
  id: string;
  outcome: string;
  section: string;
  text: string;
}
export interface Gold {
  level: number;
}
export interface ToolCall {
  tool: string;
  args: Record<string, string>;
  result: string;
}
export interface Proposal {
  artifact: string;
  outcome: string;
  level: number;
  evidence: { criterion: string; quote: string }[];
  rationale: string;
  confidence: "high" | "low";
  route: "auto" | "faculty";
  reasons: string[];
}
export interface Check {
  ok: boolean;
  problems: string[];
}
