export type Files = Record<string, string>;
export type Level = "lost" | "stops" | "fails" | "outage" | "unknown" | "careful" | "ok";

export interface WorkspaceDraft { name: string; team: string; main: string; state: string }
export interface Draft {
  module: string; current_version: string; version: string;
  current: Files; candidate: Files; workspaces: WorkspaceDraft[];
}
export interface Decision {
  version: string; kind: "patch" | "minor" | "major"; status: "stop" | "hold" | "go";
  auto: string[]; held: string[]; blocked: string[]; reasons: string[];
}
export interface AttrChange { name: string; before: string; after: string; effect: string; why: string }
export interface Change {
  address: string; action: string; was: string | null; why: string; level: Level; outcome: string; advice: string;
  attrs: AttrChange[];
}
export interface Workspace {
  name: string; team: string; rule: string; pickup: "auto" | "manual"; pickup_why: string; level: Level;
  own_change: boolean; problem: string; headline: string; waiting: number; moved?: number;
  counts: Partial<Record<"create" | "update" | "replace" | "delete" | "unknown", number>>;
  changes: Change[]; errors: { title: string; detail: string }[]; unknown: string[]; refused?: string[];
}
export interface Result {
  current_version: string; decision: Decision; options: Decision[]; contract: string[]; workspaces: Workspace[];
  fix: {
    module: string; module_count: number; workspaces: Record<string, string>; workspace_count: number;
    by_hand: string[]; destroys_before: number; destroys_after: number;
  };
  way_back: {
    checked: number; fails: string[]; destroys: number; after: number; version: string; workspaces: string[]; module: string;
    own: Record<string, string>;
  };
  notes: string;
}
