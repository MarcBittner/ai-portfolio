export const ROLES = ["visitor", "educator", "staff"] as const;
export const ACTIONS = ["read", "add", "change", "remove"] as const;
export type Role = (typeof ROLES)[number];
export type Action = (typeof ACTIONS)[number];
export type Scope = "none" | "own" | "flagged" | "all";

/** How a row leads to a user id: through zero or more lookups, then an owner column. */
export interface OwnerLink {
  steps: { column: string; table: string; key: string }[];
  owner: string;
}

export interface Rule {
  scopes: Record<Role, Record<Action, Scope>>;
  link: OwnerLink | null;
  flag: string | null;
  locked: string[];
  personal: boolean;
}

export type StaffMark =
  | { kind: "column"; table: string; key: string; column: string; value: string }
  | { kind: "claim"; key: string; value: string };

export interface Agreement {
  rules: Record<string, Rule>;
  staff: StaffMark;
  confirmed: boolean;
}

export interface Column {
  name: string;
  type: string;
  notNull: boolean;
  default: string | null;
  generated: boolean;
  pk: boolean;
  unique: boolean;
  checks: string[];
  enumLabels: string[];
}
export interface ForeignKey { column: string; schema: string; table: string; key: string }
export interface Policy {
  name: string;
  permissive: boolean;
  roles: string[];
  cmd: "ALL" | "SELECT" | "INSERT" | "UPDATE" | "DELETE";
  using: string | null;
  check: string | null;
}
export interface Relation {
  name: string;
  kind: "table" | "view" | "matview";
  rls: boolean;
  invoker: boolean;
  /** pg_relation_is_updatable: 4 update, 8 insert, 16 delete */
  updatable: number;
  userTriggers: boolean;
  columns: Column[];
  fks: ForeignKey[];
  policies: Policy[];
  reads: string[];
}
export interface OpenQuestion { id: string; title: string; why: string }
export interface Schema {
  relations: Relation[];
  questions: OpenQuestion[];
  metadata: Record<string, string>;
}

export type Status = "kept" | "leak" | "lockout" | "both" | "unproven";
export interface Cell {
  table: string;
  role: Role;
  action: Action;
  scope: Scope;
  status: Status;
  leaked: number;
  blocked: number;
  outside: number;
  inside: number;
  reason: string;
}
export type ExtraKind = "locked" | "move" | "forged";
export interface Extra { table: string; role: Role; kind: ExtraKind; label: string; status: Status; reason: string }

export interface Evidence {
  who: string;
  sql: string;
  http: string;
  rows: Record<string, string | null>[];
  said: string;
}
export interface Finding {
  id: string;
  table: string;
  role: Role;
  kind: "leak" | "lockout";
  actions: Action[];
  title: string;
  why: string;
  personal: boolean;
  weight: number;
  /** The agreement asks for something row rules cannot give, so a new repair does not help. */
  clash?: boolean;
  evidence: Evidence;
}
export interface Report {
  cells: Cell[];
  extras: Extra[];
  findings: Finding[];
  questions: OpenQuestion[];
  people: string[];
  skipped: string[];
  requests: number;
}
