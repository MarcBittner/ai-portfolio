export type Person = { id: string; name: string; level: string };
export type Load = { id: string; name: string; pages: number; night_pages: number; no_action_pages: number };
export type Action = { id: number; incident: string; title: string; owner: string | null; due: string; overdue: boolean; done: boolean };
export type Incident = { id: string; service: string; title: string; lead: string; minutes: number; date: string };
export type Service = {
  name: string; owner: string; cost: number; cost_change_percent: number; deploys_per_week: number;
  lead_hours: number; failure_percent: number; restore_minutes: number; ready: boolean; blockers: number;
};
export type Goal = { id: number; engineer: string; title: string; progress: number };
export type Desk = {
  headline: { label: string; value: string; note: string }[];
  engineers: Person[]; load: Load[]; rotation: string[]; week_starts: string[]; warnings: string[];
  incidents: Incident[]; actions: Action[]; services: Service[]; goals: Goal[];
  one_on_ones: { engineer: string; text: string }[];
};
export type Finding = { level: "blocker" | "warning"; where: string; problem: string; fix: string };
export type Review = { ready: boolean; blockers: number; warnings: number; findings: Finding[]; desk: Desk };
export type Draft = { text: string; source: string; checked: string };
export type Run = <T>(path: string, method?: string, body?: unknown) => Promise<T | null>;
