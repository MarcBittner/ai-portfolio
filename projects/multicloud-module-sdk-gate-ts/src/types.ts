export type Cloud = "aws" | "azure";
export type Bump = "none" | "patch" | "minor" | "major";

export interface Mapping {
  resource: string;
  attr: string;
  expr: string;
}

export interface Input {
  type: "string" | "bool" | "number" | "map";
  required?: boolean;
  default?: unknown;
  aws?: Mapping;
  azure?: Mapping;
}

export interface ModuleSpec {
  name: string;
  version: string;
  inputs: Record<string, Input>;
}

export interface Change {
  id: string;
  title: string;
  author: "agent" | "person";
  summary: string;
  declaredBump: Bump;
  spec: ModuleSpec;
}

export interface Finding {
  rule: string;
  message: string;
  fixable: boolean;
}

export interface StageResult {
  job: string;
  stage: "validate" | "policy" | "test" | "release";
  status: "passed" | "failed" | "skipped" | "manual";
  findings: Finding[];
  log: string[];
}

export interface Pipeline {
  change: string;
  status: "ready" | "failed";
  stages: StageResult[];
  nextVersion: string | null;
}
