export type Service = { name: string; about: string; team: string; tier: 1 | 2 | 3; hours: number; terraform: string };
export type Roster = { sre: number; borrowed: number; hours: number; nights_per_month: number; goal: "hours" | "tier" };
export type Own = { metrics: string; incidents: string };

export type MonitorRow = { key: string; name: string; minutes: number | null; pages: boolean; why: string };
export type Incident = {
  id: string; summary: string; start: number; end: number; when: string; lasted: number;
  status: "paged" | "late" | "missed"; minutes: number | null; reported_by: string; phone_minutes: number;
  monitors: MonitorRow[];
};
export type Blocker = { kind: string; text: string; line: number | null };
export type Result = {
  name: string; about: string; team: string; tier: number; limit: number; hours: number; ready: boolean;
  blockers: Blocker[]; incidents: Incident[]; pages: number; false_pages: number; nights: string[]; chat: number;
  notes: string[]; marks: { at: number; false: boolean }[];
};
export type Plan = {
  take: string[]; left: Record<string, string>; hours: number; nights: number; allowed_nights: number;
  next: { name: string; hours: number; waits: string[] }[];
  people: number; round_the_clock: boolean;
};
export type Board = {
  services: Result[]; plan: Plan; minutes: number; days: number; from: string; to: string;
  totals: { incidents: number; missed: number; pages: number; longest: number };
};
export type Chart = {
  from: number; step: number; query: string; op: string; threshold: number; unit_hint: string; clock0: string;
  groups: { name: string; values: (number | null)[] }[]; start: number; end: number; reported: number;
  reported_by: string; alerts: { at: number; event: string; group: string; pages: boolean }[];
};
export type Suggestion = {
  source: string; terraform: string; why: string; rejected: string[];
  trial: { minutes: number; false_pages: number; nights: number; also: string[] } | null;
};
export type Example = { name: string; tier: 1 | 2 | 3; hours: number; terraform: string } & Own;
