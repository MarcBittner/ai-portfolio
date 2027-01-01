/** The seven texts a rehearsal reads. Each is what the tool named in its comment already prints. */
export interface Bundle {
  /** `helm template` of the release that runs in the destination now */
  running: string;
  /** `helm template` of the release to promote, rendered for the destination */
  candidate: string;
  /** facts about the destination: registry content, secrets, models, outbound hosts */
  destination: string;
  /** tables as they are now, with some rows */
  schema: string;
  /** Flyway files not yet run there, each under a `-- file: V42__name.sql` line */
  migrations: string;
  /** SQL the running release sends, each statement under `-- workload: what it does` */
  runningQueries: string;
  candidateQueries: string;
}
export type FileKey = keyof Bundle;

/** Wrong input from the reader, worded for the reader. */
export class InputError extends Error {
  file: FileKey;
  line?: number;
  constructor(file: FileKey, message: string, line?: number) {
    super(message);
    this.name = "InputError";
    this.file = file;
    this.line = line;
  }
}

export interface Edit {
  doc: number;
  path: (string | number)[];
  from: string;
  to: string;
}

/** stop: the sync cannot get past this step. leaves: it starts, but something crosses the boundary or cannot work. */
export type FindingKind = "stop" | "leaves";

export interface Finding {
  kind: FindingKind;
  step: number;
  object: string;
  title: string;
  why: string;
  /** the pods of the object cannot start */
  noPods?: boolean;
  line: number;
  found: string;
  template?: string;
  controls: string[];
  fix?: { label: string; edits: Edit[] };
  todo?: string;
}

export interface Query {
  workload: string;
  name: string;
  sql: string;
  line: number;
}

export interface Failure {
  workload: string;
  query: string;
  release: "running" | "candidate";
  sql: string;
  error: string;
}

export interface Lost {
  what: string;
  rows: number;
}

export interface QueryResult {
  query: Query;
  /** Postgres error on the tables before the migration, or null */
  before: string | null;
  after: string | null;
}

export interface DbRun {
  engine: string;
  running: QueryResult[];
  candidate: QueryResult[];
  lost: Lost[];
  rewritten: string[];
  migrationError: { file: string; line: number; error: string } | null;
  statements: number;
}
