export interface Resource {
  id: string;
  kind: string;
  name: string;
  ns: string;
  body: Record<string, unknown>;
  deleted: boolean;
  arn?: string;
}

export type LogEvent = Record<string, string | number>;

export type Coverage = "fires" | "not-collected" | "excluded" | "unwatched";

export interface Edge {
  from: string;
  to: string;
  how: string;
  text: string;
  grants: string[];
  events: LogEvent[];
}

export interface Hop extends Edge {
  coverage: { status: Coverage; ruleIds: string[] };
}

export interface Route {
  start: string;
  hops: Hop[];
  seen: boolean;
}

export interface Rule {
  id: string;
  title: string;
  source: string;
  match: Record<string, unknown>;
  unless: Record<string, unknown>[];
  without?: { source: string; match: Record<string, unknown>; minutes: number };
}

export interface Check {
  label: string;
  who: string;
  can: string;
}
