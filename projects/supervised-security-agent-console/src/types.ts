export type Severity = "Critical" | "High" | "Medium" | "Low";

export type FindingClass =
  | "xss"
  | "default-creds"
  | "idor"
  | "path-traversal"
  | "open-redirect"
  | "public-bucket"
  | "wildcard-iam"
  | "open-db-port"
  | "prompt-leak"
  | "llm-bola"
  | "debug-exposure";

export type Tool = "http" | "s3" | "iam" | "sg" | "chat";
export type Phase = "recon" | "probe" | "verify";

export interface Action {
  id: string;
  tool: Tool;
  host: string;
  args: Record<string, string>;
  risk: "read" | "active";
  phase: Phase;
  purpose: string;
  cls?: FindingClass;
  locator?: string;
}

export interface Observation {
  status: number;
  body: string;
  headers: Record<string, string>;
}

export interface Candidate {
  cls: FindingClass;
  locator: string;
  probe: Action;
  observation: Observation;
  evidence: string;
}

export interface Hit {
  locator: string;
  evidence: string;
}

export interface Check {
  cls: FindingClass;
  detect(a: Action, o: Observation): Hit[];
  verify(c: Candidate): Action;
  confirm(c: Candidate, v: Action, o: Observation): string | null;
}

export type Ask = (system: string, user: string, maxTokens: number) => Promise<{ text: string; tier: string; label: string }>;
