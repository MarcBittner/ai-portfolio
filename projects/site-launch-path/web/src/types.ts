export type Risk = "late" | "blocked" | "tight" | "ok";

export interface Task {
  id: number;
  key: string;
  stage: string;
  title: string;
  days: number;
  team: string;
  source: string | null;
  done: boolean;
  overridden: boolean;
  blocked: string | null;
  expected: string | null;
  sequence: number;
  waiting_on: string[];
  critical: boolean;
}

export interface Summary {
  code: string;
  name: string;
  market: string;
  target: string;
  forecast: string;
  days_late: number;
  stage: string;
  risk: Risk;
  holding: { title: string; team: string; blocked: string | null } | null;
}

export interface Site extends Summary {
  chain: string[];
  tasks: Task[];
  inbox: { event_id: string; key: string; status: string; outcome: string; detail: string }[];
  audit: { id: number; actor: string; action: string; at: string; hash: string }[];
  audit_intact: boolean;
}

export interface Portfolio {
  today: string;
  stages: string[];
  sites: Summary[];
}

export interface Update {
  event_id: string;
  site: string;
  task: string;
  status: "approved" | "rejected" | "delayed";
  sequence: number;
  expected?: string;
}
