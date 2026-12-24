export type Value = string | number | boolean | null;
export type Fields = Record<string, Value>;

export interface SourceFile {
  path: string;
  text: string;
}

export interface ChangeSet {
  id: string;
  team: string;
  summary?: string;
  mustShip: boolean;
  files: SourceFile[];
}

export interface Save {
  id: string;
  name: string;
  /** 'production' for behaviour that must keep working, else the change set whose test this is. */
  owner: string;
  object: string;
  user: { profile: string; permissions: string[] };
  /** The stored record for an update; null for an insert. */
  before: Fields | null;
  values: Fields;
  expect: { result: 'saved' | 'blocked'; fields?: Fields };
}

export type Severity = 'block' | 'warn' | 'off';

export interface Release {
  production: SourceFile[];
  changeSets: ChangeSet[];
  saves: Save[];
  standards: Record<string, Severity>;
}

export interface Effect {
  kind: 'set' | 'error' | 'note';
  field?: string;
  from?: Value;
  to?: Value;
  text?: string;
}

export interface Step {
  phase: string;
  component: string;
  set: string;
  effects: Effect[];
}

export interface Overwrite {
  field: string;
  from: Value;
  to: Value;
  first: string;
  second: string;
}

export interface Outcome {
  saveId: string;
  verdict: 'pass' | 'fail' | 'unknown';
  status: 'saved' | 'blocked';
  record: Fields;
  errors: string[];
  /** Components that refused the save. */
  blockers: string[];
  mismatches: { field: string; expected: Value; actual: Value }[];
  overwrites: Overwrite[];
  trace: Step[];
  reasons: string[];
}

export interface Finding {
  id: string;
  standard: string;
  severity: Severity;
  set: string;
  path: string;
  message: string;
}

export interface Result extends Outcome {
  cause: string[];
}

/** A change made here to what a team sent, which the decision depends on. */
export interface Edit {
  set: string;
  title: string;
  consequence: string;
  preview: string;
  paths: string[];
}

export interface Analysis {
  selected: string[];
  results: Result[];
  findings: Finding[];
  decision: 'go' | 'stop' | 'review';
  /** Incoming triggers, flows and rules that no listed save runs. */
  uncovered: { set: string; name: string }[];
  recommended: string[];
  /** Why each change set outside the recommendation is left out. */
  leftOut: { id: string; reason: string }[];
}
