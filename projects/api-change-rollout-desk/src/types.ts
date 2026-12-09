export type Json = Record<string, any>;

export type Kind =
  | "operation-removed"
  | "response-field-removed"
  | "field-type-changed"
  | "required-input-added"
  | "enum-narrowed"
  | "scope-changed"
  | "missing-auth"
  | "missing-scope"
  | "missing-rate-limit"
  | "missing-idempotency"
  | "deprecation-without-sunset";

export interface Finding {
  kind: Kind;
  category: "breaking" | "standard";
  op: string;
  field?: string;
  detail: string;
}

export interface Consumer {
  team: string;
  timezone: string;
  uses: { op: string; callsPerDay: number; fields: string[]; scopes: string[] }[];
}

export interface Impact {
  team: string;
  timezone: string;
  callsPerDay: number;
  breaks: Finding[];
}

export type Verdict = "blocked" | "migrate-first" | "ship";

export interface Review {
  verdict: Verdict;
  findings: Finding[];
  impact: Impact[];
  claimConflict: boolean;
  injection: boolean;
  plan: { step: string; detail: string }[];
}
